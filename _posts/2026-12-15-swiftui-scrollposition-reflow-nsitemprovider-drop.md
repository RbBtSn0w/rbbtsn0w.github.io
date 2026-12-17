---
layout: post
title: "SwiftUI 两个隐蔽的布局与拖放坑：scrollPosition 重排漂移与 NSItemProvider 会话过期"
date: 2026-12-15 09:00:00 +0800
categories: [iOS, Xcode]
tags: [swiftui, ipados, scrollposition, nsitemprovider, drag-and-drop, swift, ios]
description: "拆解 SwiftUI 在 iPadOS 上最容易忽略的两个坑：排版面板触发重排导致 scrollPosition 锚点漂移，以及 NSItemProvider 拖放会话结束后备选文件读取失效与取消包装。"
image:
  path: /assets/img/post/swiftui-scrollposition-reflow-nsitemprovider-drop/cover.png
  alt: "SwiftUI 布局锚点与 iPadOS 拖放会话边界：排版重排隔离与双路文件加载"
mermaid: true
---

在 iPhone 单栏和固定字号下，SwiftUI 的 `ScrollView` 和 `.onDrop` 很少出岔子。可一旦把应用搬上 iPadOS 分屏、允许用户实时调字号行距，或者支持从“文件”App 直接拖入文稿，两个平时很难在模拟器里测出来的毛病就会浮出水面：

1. **打开排版设置调一下字号，关掉弹窗后文章突然跳偏甚至回到顶部**——`scrollPosition(id:)` 把文字重排（Reflow）引起的布局变化当成了用户在滚动；
2. **从“文件”App 拖入文件时，`loadFileRepresentation` 偶尔失败，你想在失败回调里换读 `UTType.fileURL`，结果系统直接拒绝访问**——因为拖放会话（Drop Session）已经结束了。

这两类问题都跟具体的业务无关，几乎所有阅读器、编辑器和带文件导入的 iPadOS / macOS SwiftUI 应用都会撞上。

## 一、`scrollPosition(id:)` 在排版重排时的锚点漂移

iOS 17 引入 `scrollPosition(id:)` 之后，记录长文章阅读进度变得非常顺手：给 `LazyVStack` 里的每个段落挂上 `.id(index)`，把当前可见段落的索引双向绑定到状态里就行。

但如果你允许用户通过一个 `.sheet` 面板实时调节字号、行距或正文栏宽（这类动态尺寸与容器布局变化在 [iOS 可调整窗口的迁移与验证](/posts/ios-app-resizability-retire-uiscreen-main/) 里也出现过类似边界），直接把排版状态绑进正文就会触发两层连锁反应：

- **每一帧滑块拖动都在重排底层正文**：用户在滑块上拖一下，背后的 `LazyVStack` 就全量重算一次高度，不仅掉帧，还会不断触发 `scrollPosition(id:)` 的 `Binding.set` 回调；
- **重排触发的索引变化覆盖了原本的阅读锚点**：高度一变，原来排在屏幕顶端的第 42 段被挤出视口，SwiftUI 顺手把 `scrollPosition` 改写成 `38` 或 `0`。等用户满意地关掉弹窗，页面已经停在错误的位置上。

解法分两步：**弹窗打开期间冻结正文排版、屏蔽 `scrollPosition` 回写；弹窗关闭时如果排版参数真的变了，再一次性重排并用 `ScrollViewReader` 把视图锚回原来的段落。**

```swift
import SwiftUI

struct TypographyMetrics: Equatable {
    var fontSize: Double = 17
    var lineSpacing: Double = 6
    var columnWidth: Double = 640
}

struct ArticleReaderView: View {
    let paragraphs: [String]
    @State private var currentMetrics = TypographyMetrics()
    @State private var editingMetrics: TypographyMetrics?
    @State private var isFormatting = false
    @State private var anchorIndex: Int? = 0

    var body: some View {
        // Freeze the article behind the sheet; reflow once on dismissal.
        let activeMetrics = isFormatting ? (editingMetrics ?? currentMetrics) : currentMetrics

        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 16) {
                    ForEach(paragraphs.indices, id: \.self) { index in
                        Text(paragraphs[index])
                            .font(.system(size: activeMetrics.fontSize))
                            .lineSpacing(activeMetrics.lineSpacing)
                            .id(index)
                    }
                }
                .frame(maxWidth: activeMetrics.columnWidth, alignment: .leading)
                .padding(24)
                .frame(maxWidth: .infinity)
                .scrollTargetLayout()
            }
            .scrollPosition(id: Binding(
                get: { anchorIndex },
                set: { newValue in
                    guard !isFormatting, editingMetrics == nil else { return }
                    anchorIndex = newValue
                }
            ))
            .onChange(of: isFormatting) { _, editing in
                guard !editing else { return }
                defer { editingMetrics = nil }
                guard let snapshot = editingMetrics,
                      snapshot != currentMetrics,
                      let index = anchorIndex, index > 0 else { return }
                proxy.scrollTo(index, anchor: .top)
            }
            .toolbar {
                Button("排版") {
                    editingMetrics = currentMetrics
                    isFormatting = true
                }
            }
            .sheet(isPresented: $isFormatting) {
                TypographySheet(metrics: $currentMetrics)
                    .presentationDetents([.medium])
            }
        }
    }
}
```

这里有三个很容易漏掉的小细节：

1. **为什么同时判断 `!isFormatting` 和 `editingMetrics == nil`**：`.sheet` 退场动画和 `onChange(of: isFormatting)` 的触发存在时序差，只在 `onChange` 的 `defer` 里清掉 `editingMetrics`，能确保重排对齐完成前不会有残余的滚动回调把 `anchorIndex` 改歪。
2. **弹窗里如果提供“恢复默认”或“即时预览文字”**：弹窗内部自己的示例预览区直接绑定 `currentMetrics`，用户依然能实时看到字体效果，只是不让背后正在滚动的大长文跟着每一帧一起抖。
3. **只对 `index > 0` 调用 `proxy.scrollTo`**：用户在文章最顶端时没必要强行滚一次，省掉顶部弹性回弹的闪烁。

## 二、iPadOS 上的 `NSItemProvider` 拖放：为什么“失败后再换备选格式”会直接被拒

另一个高频坑发生在多格式文件拖放上。写 `.onDrop(of:delegate:)` 或解析 `NSItemProvider` 时，常见逻辑是优先调用 `loadFileRepresentation(forTypeIdentifier:)` 读取更精确的自定义格式，如果失败了再退回 `UTType.fileURL` 兜底。

在 macOS Finder 拖入文件时，这套“先试 A、失败再试 B”通常没问题；但到了 iPadOS（尤其跨“文件”App 或第三方 File Provider 拖放），你会发现只要主请求失败，你在失败回调里再向同一个 `NSItemProvider` 发起 `loadDataRepresentation(forTypeIdentifier: UTType.fileURL.identifier)`，系统往往直接报错——**因为拖放会话在 `performDrop` 返回后就已经关闭，异步回调发生时 `NSItemProvider` 已经失去了会话授权。**

```mermaid
sequenceDiagram
    autonumber
    participant Drop as performDrop (会话有效期内)
    participant Prov as NSItemProvider
    participant Primary as loadFileRepresentation(主格式)
    participant Fallback as loadDataRepresentation(fileURL 备选)

    Drop->>Prov: 同时发起主请求与备选请求
    Drop-->>Prov: performDrop 返回，拖放会话结束
    alt 主格式成功
        Primary-->>Drop: 同步读取临时文件后取消备选 Progress
    else 主格式失败（非用户取消）
        Primary-->>Drop: 触发回退
        Fallback-->>Drop: 从 AsyncStream 取出已拿到的本地 URL
    end
```

要让备选通道在会话关闭后依然可用，必须在 `performDrop` 返回之前**同时启动两个请求**，把备选 `URL` 放进一个 `AsyncStream`，只有当主路径失败（且不是用户主动取消）时才去消费这个流；主路径一旦成功，立刻把备选的 `Progress` 取消掉：

```swift
import Foundation
import UniformTypeIdentifiers

enum DroppedDocumentLoader {
    static func load(
        _ provider: NSItemProvider,
        preferredType: UTType,
        request: Progress = Progress(totalUnitCount: 1),
        readURL: @escaping @Sendable (URL) throws -> Data = readSecurityScopedData,
        completion: @escaping @Sendable (Result<Data, Error>) -> Void
    ) {
        let fallback = AsyncStream<URL?>.makeStream()
        let alternateLoad: Progress?

        if provider.registeredTypeIdentifiers.contains(UTType.fileURL.identifier) {
            alternateLoad = provider.loadDataRepresentation(forTypeIdentifier: UTType.fileURL.identifier) { data, _ in
                let url = data.flatMap { URL(dataRepresentation: $0, relativeTo: nil) }
                fallback.continuation.yield(url.flatMap { $0.isFileURL ? $0 : nil })
                fallback.continuation.finish()
            }
        } else {
            alternateLoad = nil
            fallback.continuation.finish()
        }

        let primaryLoad = provider.loadFileRepresentation(forTypeIdentifier: preferredType.identifier) { url, error in
            guard !request.isCancelled else { return }
            if let url {
                alternateLoad?.cancel()
                // The provider owns this temporary URL only until this closure returns.
                completion(Result { try readURL(url) })
                return
            }

            let failure = error ?? CocoaError(.fileReadUnknown)
            if isCancellation(failure) {
                alternateLoad?.cancel()
                completion(.failure(CocoaError(.userCancelled)))
                return
            }

            Task.detached(priority: .userInitiated) {
                for await alternateURL in fallback.stream {
                    guard !request.isCancelled, let alternateURL else { break }
                    completion(Result { try readURL(alternateURL) })
                    return
                }
                completion(.failure(failure))
            }
        }

        request.cancellationHandler = {
            fallback.continuation.finish()
            primaryLoad.cancel()
            alternateLoad?.cancel()
        }
    }

    private static func isCancellation(_ error: Error) -> Bool {
        var current: Error? = error
        for _ in 0..<8 {
            guard let err = current else { break }
            if err is CancellationError
                || (err as? CocoaError)?.code == .userCancelled
                || (err as? URLError)?.code == .cancelled {
                return true
            }
            current = (err as NSError).userInfo[NSUnderlyingErrorKey] as? Error
        }
        return false
    }

    private static func readSecurityScopedData(_ url: URL) throws -> Data {
        let accessed = url.startAccessingSecurityScopedResource()
        defer { if accessed { url.stopAccessingSecurityScopedResource() } }
        return try Data(contentsOf: url)
    }
}
```

写这段加载器时，另外三个边界也必须一起兜住：

1. **`loadFileRepresentation` 给的临时 URL 只在回调返回前有效**。不要把 `url` 扔进一个异步 `Task` 里再打开，否则闭包一返回系统就可能把临时文件删掉；必须在回调返回前同步完成 `Data(contentsOf:)` 或拷贝到自己的沙盒目录（沙盒内安全作用域权限与临时目录拷贝的更多边界，可以参考 [macOS App Sandbox 的授权防线](/posts/macos-app-sandbox-read-only-bookmark-atomic-replace/)）。
2. **`NSItemProvider` 会把用户取消包在多层 `NSUnderlyingErrorKey` 里**。直接判断 `error as? CocoaError` 的顶层错误码常常匹配不到 `.userCancelled`，结果把“用户拖一半松手取消”当成文件损坏弹报错弹窗。顺着 `NSUnderlyingErrorKey` 往下拆几层就能准确识别出来。
3. **取消与迟到回调的隔离**。大文件从 iCloud Drive 拉取时用户可能再次拖入新文件或点取消，把外层传入的 `Progress` 挂好 `cancellationHandler` 联动取消 `primaryLoad` 与 `alternateLoad`，再在视图层比对当前的 `Progress` 引用，就能彻底挡掉上一次拖放的迟到结果覆写当前界面。

---

这两类问题有个共同点：它们在开发机、小文件、固定字号的常规测试里几乎不会露面，只有真正放到 iPadOS 分屏、大文件 File Provider 和用户高频操作里才会暴露。如果正处于架构选型阶段，也可以对照参考 [SwiftUI 三位创始人的幕后坦白：为什么没开源、何时下沉 AppKit，以及 AI 时代的小众原生软件](/posts/swiftui-cofounders-hybrid-stack-ai-apps/)，进一步厘清声明式视图层与 AppKit/UIKit 底层之间的边界。

你在开发 iPadOS / macOS SwiftUI 应用时，遇到过更棘手的系统组件坑吗？评论区可以按场景对号入座：

- **A.** `ScrollView` / `List` 布局刷新时滚动位置乱跳
- **B.** `NSItemProvider` / `.fileImporter` 的沙盒权限或异步回调失效
- **C.** 上面两个都踩过，而且至今靠 `DispatchQueue.main.asyncAfter` 硬抗

如果你在 `scrollPosition` 或 `.onDrop` 上用过更稳的写法，欢迎在评论区贴出来交流。
