---
layout: post
title: "AVFoundation 音频闪避：音量渐变、语音停顿与 Swift 并发边界"
date: 2026-10-19 20:00:00 +0800
categories: [Engineering, Apple]
tags: [swift, avfoundation, audio, macos, ios, concurrency]
description: "梳理 AVAudioPlayer 实现背景音乐与语音旁白闪避的关键细节：用快降慢升和延迟窗口消除突兀起伏，借 generation 淘汰过期任务，并厘清 iOS 音频会话与 Swift 并发隔离边界。"
image:
  path: /assets/img/post/avfoundation-smooth-audio-ducking-mixing/cover.png
  alt: "AVFoundation 音频闪避与平滑混音架构示意"
cover: "/assets/img/post/avfoundation-smooth-audio-ducking-mixing/cover.png"
article_type: news
mermaid: true
---

在有声读物、绘本或语音播报类应用里，背景音乐和人声旁白经常需要同时播放。为了不让配乐盖过人声，通常会在语音响起时压低背景音，播完后再抬回来——也就是工程里常说的音频闪避（Audio Ducking）。

KeyTales 的音频改造采用的正是这套思路。表面上看，这只是在回调里改一下 `volume` 属性的小功能，但真正做到听感自然、跨端稳定，需要把音量过渡、分段语音停顿、系统音频会话和 Swift 并发隔离几件事分别理顺。

## 一、直接改 `volume` 为什么听感很生硬

最直观的入门写法，是在播报开始和结束时直接赋值（示例省略播放器与语音合成器的初始化）：

```swift
func playVoice() {
  bgmPlayer.volume = 0.1
  speechSynthesizer.speak(utterance)
}

func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
  bgmPlayer.volume = 0.5
}
```

这套写法把两个性质完全不同的问题搅在了一起：

- **瞬态切换突兀**：增益在单帧内陡降陡升，人耳很容易察觉断层；在某些配乐素材和播放链路上，甚至会带出刺耳的 click/pop 爆音。
- **分段播报导致反复起伏**：长段旁白通常会拆成多条 `AVSpeechUtterance` 依次送进合成器。如果每播完一条就立刻把背景音乐拉回原音量，隔两三百毫秒下一条开始又瞬间压下去，配乐听起来就会忽大忽小、像在“拉风箱”。

前者要靠音量渐变解决，后者要靠恢复延迟防抖解决。只处理其中一个，听感依然会发涩。

## 二、快降慢升，再给恢复留出缓冲窗

`AVAudioPlayer` 提供了 `setVolume(_:fadeDuration:)`，可以在指定时长内平滑过渡音量。实践里把下压和恢复设成不对称时长，效果通常比对称渐变自然得多。以一组常见参数为例：

- 语音开始时，在 `0.15s` 内将播放器音量参数压到 `0.12`，迅速给首字让出空间；
- 一条语音结束后不急着回弹，先留出 `0.35s` 的观察窗口；
- 窗口期内如果没有新语音进来，再用 `0.8s` 缓缓抬回 `0.45`。

调参时有两个直觉上的坑值得留意。一是播放器里的 `0.12` 和 `0.45` 只是增益参数，人耳对响度的感知并不是线性的，把数值砍半并不等于听起来轻一半；二是缓冲窗口本身存在权衡——窗口拉长能包容更长的段间停顿，但整段话讲完后，背景音乐也会明显慢半拍才回来，最终取值需要结合文本分段方式、语速和配乐风格来定。

另外，按 [AVAudioPlayer.setVolume(_:fadeDuration:) 文档](https://developer.apple.com/documentation/avfaudio/avaudioplayer/setvolume(_:fadeduration:))，这个接口只接收目标音量和过渡时长，并不支持自定义渐变曲线。如果产品对精细的对数曲线、多轨混音或实时音效链路有要求，再考虑换到 `AVAudioEngine`。

把快降慢升和延迟防抖串起来，整条时序链路如下：

```mermaid
%% caption: 语音播报与背景音乐快降慢升的防抖时序
sequenceDiagram
    autonumber
    participant Voice as SpeechSynthesizer
    participant Monitor as SpeechActivityMonitor
    participant Player as BackgroundMusicPlayer
    participant HW as CoreAudio

    Voice->>Monitor: didStart(utterance A)
    Monitor->>Player: setDucked(true)
    Player->>HW: setVolume(0.12, fade: 0.15s)
    Voice->>Monitor: didFinish(utterance A)
    Note over Monitor: 等待 350ms 静音窗口
    Voice->>Monitor: didStart(utterance B)
    Note over Monitor: generation 递增，前一次恢复失效
    Voice->>Monitor: didFinish(utterance B)
    Note over Monitor: 350ms 内无新语音
    Monitor->>Player: setDucked(false)
    Player->>HW: setVolume(0.45, fade: 0.8s)
```

## 三、用递增 `generation` 淘汰过期恢复任务

为了把零散的 utterance 开始、结束和取消事件整理成单一的“是否在说话”状态，可以抽一个 `@MainActor` 监听组件 `SpeechActivityMonitor`，委托回调只负责把事件转投进来：

```swift
import AVFoundation
import Foundation

@MainActor
protocol SpeechActivityReporting: AnyObject {
  var onSpeakingChanged: ((Bool) -> Void)? { get set }
}

@MainActor
final class SpeechActivityMonitor: NSObject, AVSpeechSynthesizerDelegate, SpeechActivityReporting {
  static let quietDelay: TimeInterval = 0.35

  var onSpeakingChanged: ((Bool) -> Void)?
  private var isSpeaking = false
  private var generation = 0

  // MARK: - AVSpeechSynthesizerDelegate

  nonisolated func speechSynthesizer(
    _ synthesizer: AVSpeechSynthesizer, didStart utterance: AVSpeechUtterance
  ) {
    Task { @MainActor in self.utteranceStarted() }
  }

  nonisolated func speechSynthesizer(
    _ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance
  ) {
    Task { @MainActor in self.utteranceEnded() }
  }

  nonisolated func speechSynthesizer(
    _ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance
  ) {
    Task { @MainActor in self.utteranceEnded() }
  }

  // MARK: - Activity aggregation

  func utteranceStarted() {
    generation += 1
    report(true)
  }

  func utteranceEnded() {
    generation += 1
    let currentToken = generation

    Task { @MainActor [weak self] in
      try? await Task.sleep(for: .seconds(Self.quietDelay))
      guard let self, self.generation == currentToken else {
        return
      }
      self.report(false)
    }
  }

  private func report(_ speaking: Bool) {
    guard speaking != isSpeaking else { return }
    isSpeaking = speaking
    onSpeakingChanged?(speaking)
  }
}
```

这里没有去维护待取消的 `Task` 引用，而是用了一个递增的整型标记 `generation`：每次状态变动都把它加一，延迟恢复任务启动时记下当时的值；等睡眠结束，只要发现当前的 `generation` 已经变了，说明等待期间有新事件发生，旧任务直接安静退出。

这种做法省掉了不少句柄管理和取消竞态代码，但也有两个边界要靠上层兜底：一是 `generation` 只判断“恢复任务有没有过期”，如果上游本身会出现回调乱序，要单独处理；二是用户手动停止播报、切页或换语音源时，记得显式重置监听器状态。

## 四、iOS 音频会话与 macOS 生命周期分别治理

双端共用播放器封装时，系统层面的音频仲裁差异很大，必须分开看待。

### iOS：分清次要音频避让和系统中断

背景音乐作为陪伴型次要音频，通常希望跟着机身静音开关走，同时不打断用户后台正在听的音乐或播客。这种场景下给 `AVAudioSession` 配置 [`.ambient` 类别](https://developer.apple.com/documentation/avfaudio/avaudiosession/category-swift.struct/ambient) 并加上 `.mixWithOthers` 是标准做法。

除了设置类别，还需要在启动时读取 `secondaryAudioShouldBeSilencedHint` 并监听 `silenceSecondaryAudioHintNotification`，在系统要求避让次要音频时暂停配乐。不过按 Apple 的 [silenceSecondaryAudioHintNotification 文档](https://developer.apple.com/documentation/avfaudio/avaudiosession/silencesecondaryaudiohintnotification)，**只有 App 处在前台且音频会话处于激活状态时，才会收到这条通知**。因此音频管理层在激活会话或每次切回前台时，最好主动再读一次当前的提示状态，避免沿用切后台之前的旧值。

另一个容易漏掉的点是，[secondaryAudioShouldBeSilencedHint](https://developer.apple.com/documentation/avfaudio/avaudiosession/secondaryaudioshouldbesilencedhint) 只负责次要音频避让；电话打断、闹钟响起以及耳机拔插带来的音频路由变化，走的是独立的通知通道，需要分开监听并决定恢复策略。

### macOS：靠窗口和页面生命周期控停

原生 macOS 应用没有 iOS 这套全局 `AVAudioSession` 仲裁。背景音乐在窗口关闭、最小化或离开阅读页时要不要停，全看产品自身约定——如果音乐只属于某个具体页面，直接把启停挂在该页面的生命周期上，最能避免“窗口都关了、音乐还在后台循环”的尴尬。

## 五、播放器参考实现与 Swift 并发边界

下面给出一个精简版的 `BackgroundMusicPlayer`，聚焦在循环播放、冷启动淡入、音量闪避和 iOS 次要音频避让上；至于会话激活、回前台状态刷新、中断恢复和错误上报，通常交由上层音频协调器统一接入：

```swift
import AVFoundation
import Foundation

@MainActor
protocol BackgroundMusicPlaying: AnyObject {
  func play(track: URL)
  func stop()
  func setDucked(_ ducked: Bool)
}

@MainActor
final class BackgroundMusicPlayer: BackgroundMusicPlaying {
  static let volume: Float = 0.45
  static let duckedVolume: Float = 0.12

  private var player: AVAudioPlayer?
  private var currentTrackURL: URL?
  private var isDucked = false
  private var isSilencedBySystem = false

  // Written once in init, read once in deinit.
  nonisolated(unsafe) private var silenceObserver: NSObjectProtocol?

  init() {
    #if os(iOS)
    let session = AVAudioSession.sharedInstance()
    try? session.setCategory(.ambient, mode: .default, options: [.mixWithOthers])
    isSilencedBySystem = session.secondaryAudioShouldBeSilencedHint

    silenceObserver = NotificationCenter.default.addObserver(
      forName: AVAudioSession.silenceSecondaryAudioHintNotification,
      object: session,
      queue: .main
    ) { [weak self] notification in
      let raw = notification.userInfo?[AVAudioSessionSilenceSecondaryAudioHintTypeKey] as? UInt
      let begins = raw.flatMap(AVAudioSession.SilenceSecondaryAudioHintType.init(rawValue:)) == .begin
      MainActor.assumeIsolated {
        self?.setSilencedBySystem(begins)
      }
    }
    #endif
  }

  deinit {
    if let silenceObserver {
      NotificationCenter.default.removeObserver(silenceObserver)
    }
  }

  func play(track: URL) {
    if currentTrackURL != track {
      player?.stop()
      player = try? AVAudioPlayer(contentsOf: track)
      player?.numberOfLoops = -1
      player?.prepareToPlay()
      currentTrackURL = track
    }

    guard !isSilencedBySystem, let player, !player.isPlaying else { return }

    player.volume = 0
    player.play()
    player.setVolume(targetVolume, fadeDuration: 1.2)
  }

  func stop() {
    player?.stop()
    player = nil
    currentTrackURL = nil
  }

  func setDucked(_ ducked: Bool) {
    guard ducked != isDucked else { return }
    isDucked = ducked

    player?.setVolume(targetVolume, fadeDuration: ducked ? 0.15 : 0.8)
  }

  private var targetVolume: Float {
    isDucked ? Self.duckedVolume : Self.volume
  }

  private func setSilencedBySystem(_ silenced: Bool) {
    isSilencedBySystem = silenced
    if silenced {
      player?.pause()
    } else if let currentTrackURL {
      play(track: currentTrackURL)
    }
  }
}
```

在 Swift 6 严格并发检查下，这段代码里有两处隔离细节值得单独拎出来说：

- **通知闭包回切主隔离域**：因为 `addObserver` 显式指定了 `queue: .main`，回调一定在主线程触发，用 `MainActor.assumeIsolated` 即可安全调用 `@MainActor` 方法。
- **析构函数里的观察者解绑**：`deinit` 默认是非隔离的，直接访问 `@MainActor` 属性会触发编译错误。如果工具链已经支持 Swift 6.2 的 `isolated deinit`，直接给析构加上隔离最干净；在较早的工具链下，用 `nonisolated(unsafe)` 是常见折中，但前提是把写操作严格收口在 `init` 里——一旦后续改成允许动态重绑观察者，就必须重新设计并发安全边界。关于 Swift 6 下这类隔离陷阱的更多拆解，可延伸阅读 [Swift 6 数据隔离与 Sendable 实践](/posts/swift-6-strict-concurrency-traps/)。

## 六、上线前值得过一遍的验证项

编译器能帮你守住并发隔离，但听感顺不顺耳、系统事件切得干不干净，只能在目标设备上实测确认：

| 检查项 | 测试方式 | 关注重点 |
| :--- | :--- | :--- |
| 音量过渡 | 目标设备戴耳机听测，必要时录出音频看波形 | 压低与恢复过渡平滑，没有明显爆音 |
| 分段连播 | 连播多条 utterance，拉长和缩短段间停顿 | 缓冲窗内稳定压低，整段结束后自然回弹 |
| 系统音频竞争 | 播放时打开其他音乐、拨动静音键、模拟来电和拔插耳机 | 次要音频避让和中断恢复各归其位 |
| 生命周期与并发 | 关页、关窗、停播；开启严格并发检查构建 | 无残留后台播放，编译零并发警告 |

如果业务后期演进到多音轨混音、实时滤波或均衡器，把底层实现替换成 `AVAudioEngine` 即可——外层的 `BackgroundMusicPlaying` 协议和 `SpeechActivityMonitor` 已经把状态协同和播放器解耦开来，换完底层后再把上面四项回归一遍就稳了。
