---
layout: post
title: "SwiftUI 三位创始人的幕后坦白：为什么没开源、何时下沉 AppKit，以及 AI 时代的小众原生软件"
date: 2026-12-06 09:55:00 +0800
categories: [Engineering, Apple]
tags: [swiftui, appkit, swift, bitrig, xcode, architecture, indie-dev, ai-agent]
description: "结合 Swiftsonic 2026 SwiftUI 创始人 Q&A，拆解未开源真相、if 与三元身份差异、SwiftUI 下沉 AppKit 边界，及独立开发者的原生实践。"
image:
  path: /assets/img/post/swiftui-cofounders-hybrid-stack-ai-apps/cover.png
  alt: "SwiftUI 声明层、AppKit 原生层与 Metal 底层渲染三层毛玻璃混合架构意象图"
mermaid: true
---

2026 年 11 月底在纳什维尔落幕的首届 **Swiftsonic** 大会上，有一场颇为难得的圆桌问答（[YouTube 完整回放](https://www.youtube.com/watch?v=52w9DESr6J0){:target="_blank" rel="noopener"}）。台上坐着的不是普通布道者，而是当年在苹果亲手把 SwiftUI 带出来的三位联合创始人兼前工程经理——**Kyle Macomber**、**Jacob Xiao**、**Matt Ricketson**，以及在苹果开发者关系（WWDR）担任多年 SwiftUI 布道师的 **Betsy Langowski**。离开苹果后，他们聚在一起创立了面向 Apple 平台的 AI 原生开发工具公司 **Bitrig**。

看完整场问答，最打动工程师的其实不是八卦，而是他们离开苹果身份束缚后，对几个长期困扰 Apple 社区的核心问题给出了极少听到的坦白回答：**SwiftUI 为什么终究没有开源？`@ViewBuilder` 和 `if` 语法背后的类型系统账单怎么算？连 SwiftUI 之父自己做产品，为什么照样下沉 AppKit 甚至 Metal？以及 AI 把编码门槛打穿之后，原生软件会流向哪里？**

这篇文章不做流水账式翻译，而是把这场问答里最具工程含金量的四组判断拆开，对照 Swift 语言演进提案、Xcode 27 底层协议，以及我在 Mac App Store 实际维护三款原生小众工具（**Levelory**、**ParcelScope**、**Fubiao**）的踩坑经验，理清对一线 Apple 开发者真正可复用的架构边界。

---

## 一、SwiftUI 为什么没开源，以及声明式语法背后的类型账单

### 1. 不是不想开源，而是底层与 UIKit 私有栈深度焊死

被问及开源话题时，三位前经理直言，团队内部确实认真讨论过开源 SwiftUI，甚至一度把它看作呼应 Swift 开源文化的目标之一。但真正落到工程上，现实阻力几乎无法绕过：

- **私有依赖过深**：SwiftUI 并非像 Swift 标准库那样能脱离宿主独立编译。它底层重度依赖 UIKit/AppKit 的大量私有 API，以及系统级的文本排版与渲染管线，外部社区根本不可能直接 `swift build` 并提交可运行的 PR。
- **“Code Drop”的商业举证难题**：如果退一步，只做一次性的源码公开（类似部分系统组件的只读代码发布），当时团队既觉得不够诚意，也很难向苹果高层证明这对商业闭环的直接收益。如今回头看，他们才承认哪怕只是只读代码发布，对社区排查黑盒行为也极具价值。

这个细节其实解释了为什么 SwiftUI 开发者常有一种“隔着毛玻璃调参”的无力感：**你面对的不是一个纯 Swift 实现的轻量视图库，而是一层架在苹果数十年私有 UI 渲染基础设施之上的声明式抽象。** 一旦触及那层私有基础设施没有暴露给声明式模型的角落，硬顶 SwiftUI 往往事倍功半。

### 2. 从方括号废案、逗号争论到 `if` 与三元运算符的本质分野

在回应 *Hacking with Swift* 作者 Paul Hudson 关于 Swift 5.1 语法适配的提问时，团队披露了两段颇具戏剧性的语言演进插曲：

1. **差点用方括号嵌套视图**：早期团队曾考虑用下标语法（`subscript`）来组织子视图层级，后来担心在 Swift 社区树立奇怪的 API 设计先例，才推动了 Swift 5.1 里的 Function Builders（后在 [SE-0289](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0289-result-builders.md){:target="_blank" rel="noopener"} 中正式定型为 Result Builders，即我们每天写的 `@ViewBuilder`）。
2. **多行省略逗号提案的落空**：他们还提到苹果软件工程高级副总裁 Craig Federighi 对代码视觉整洁度要求极高，早年曾深入探讨过省略多行表达式列表末尾逗号的方案——对应的 Swift Evolution 提案 [SE-0257](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0257-elide-comma.md){:target="_blank" rel="noopener"} 在社区和 Chris Lattner 的反对声中最终被退回修改（Returned for revision）。最终 SwiftUI 靠 Result Builder 的语句块转换拿到了“不用写逗号”的清爽视觉，同时没有破坏 Swift 通用集合字面量的语法一致性。

比语法轶事更值得一线开发者吃透的，是问答里聊到的 **`if` 语句与三元运算符（`? :`）的架构分野**。团队最初是为了解决消息列表动态增删项的痛点才把控制流引入视图构建器，但它顺手定下了 SwiftUI 最容易被误解的底层语义——**结构身份（Structural Identity）**：

- **`if / else` 走的是 `ViewBuilder.buildEither`**，编译后生成 `_ConditionalContent<TrueContent, FalseContent>`。在 SwiftUI 眼里，两个分支是**两个独立身份的视图槽位**；条件一翻转，旧分支销毁（内部的 `@State`、输入焦点、动画上下文随之重置），新分支重建。
- **三元运算符 `? :` 强制两侧返回同一类型**，编译期压根不拆分支。SwiftUI 看到的是**同一个身份的视图在不同状态间切换属性**，因此状态得以保留，过渡动画也天然连续。

下面这段最小 SwiftUI 示例可以直接说明两者的行为差异（完整可编译的对比骨架，省略 App 入口）：

```swift
import SwiftUI

struct CounterChip: View {
  let highlighted: Bool
  @State private var taps = 0

  var body: some View {
    Button("Taps: \(taps)") {
      taps += 1
    }
    .padding(.horizontal, 12)
    .padding(.vertical, 6)
    // ✅ 三元运算符位于同一视图类型内部：保持结构身份稳定，仅更新属性与过渡动画
    .background(highlighted ? Color.accentColor : Color.secondary.opacity(0.2))
    .clipShape(Capsule())
  }
}

struct IdentityComparisonView: View {
  @State private var isHighlighted = false

  var body: some View {
    VStack(spacing: 16) {
      // ❌ if/else 编译为 _ConditionalContent：切换 isHighlighted 会销毁并重建 CounterChip，taps 清零
      if isHighlighted {
        CounterChip(highlighted: true)
      } else {
        CounterChip(highlighted: false)
      }

      // ✅ 单一视图分支，把条件差异收进内部三元表达式：切换高亮时 taps 计数与颜色过渡保持连续
      CounterChip(highlighted: isHighlighted)

      Toggle("Highlight", isOn: $isHighlighted)
    }
    .padding()
  }
}
```

团队在台上坦承，`if` 与 `? :` 的直觉落差确实算一点设计遗憾，但从类型系统视角看这并非偶然——正如我在 [Swift 6 严格并发检查下的数据隔离与 Sendable 实战陷阱](/posts/swift-6-strict-concurrency-traps/) 中拆解过的一样，Swift 生态的底层哲学一贯是**把生命周期与边界语义尽量前移到静态类型里表达**。读懂这一点，日常写 SwiftUI 就不会再把“偶发状态丢失”归咎于框架抽风。

---

## 二、破除“纯 SwiftUI 教条”：连创始团队都在用的三层混合栈

面对“SwiftUI 到底适不适合复杂生产环境”这个老问题，三位 SwiftUI 创始人并没有为了昔日作品唱赞歌，而是直接摊开了他们开发 Bitrig 的真实技术栈：

> 先用 **SwiftUI** 快速搭起功能和常规界面；遇到 API 缺失或性能天花板，立刻下沉到 **AppKit / UIKit**；到了对流畅度要求极致的自定义文本渲染场景，甚至直接用 AI 辅助手写了一套基于 **Metal** 的排版引擎。

这番话其实替所有纠结“要不要 100% 纯 SwiftUI”的团队画上了句号。**架构选型不是阵营表态，而是把每一层放回它最擅长的职责区间**：

```mermaid
flowchart TB
    subgraph L1["1. 声明式业务层 (SwiftUI)"]
        S1["设置面板 / 引导页 / 表单 / 常规业务视图"]
        S2["优势：高频迭代成本低、状态驱动直观"]
    end

    subgraph L2["2. 系统边界与高频交互层 (AppKit / UIKit / Foundation)"]
        A1["全局快捷键 / 无焦点浮窗 / 高密度列表响应"]
        A2["NSOpenPanel 与 NSSavePanel 权限校验 / App Sandbox 降权"]
        A3["Safari Native Messaging / 跨进程协调"]
    end

    subgraph L3["3. 极致吞吐与自定义渲染层 (Metal / CoreGraphics / CoreAudio)"]
        M1["自定义文本排版 / 图像与 GPU 物理计算 / 低延迟音视频管线"]
    end

    L1 -->|"触达 API 缺失或延迟上限时下沉"| L2
    L2 -->|"触达 CPU 渲染或吞吐上限时下沉"| L3
```

过去一年我在独立开发 macOS 原生应用时，走的几乎是同一条务实路线。结合两款已上架 Mac App Store 的真实工程边界，能更直观看到“下沉”发生在哪里：

| 工程切面 | 继续留在 SwiftUI | 必须果断下沉 AppKit / Foundation / 底层 | 真实生产案例与取舍 |
| :--- | :--- | :--- | :--- |
| **高频唤起与高密度扫视** | 普通设置页、偏好配置窗口 | 鼠标附近毫秒级唤起的无侵入面板、极低行高与零掉帧键盘导航 | 打造本地剪贴板工具 **Levelory** 时，为了保证 0.5 秒内扫视数十条历史记录并做到近乎隐形的全局呼出，核心窗口与键盘流转直接锚定在 **Swift 6 + AppKit**，避开了“卡片化、大留白”的交互惯性与额外内存常驻（见 [Levelory 原生设计手记](/posts/introducing-levelory/) 与 [本地优先隐私与 Keychain 架构](/posts/mac-clipboard-security-local-first/)） |
| **App Sandbox 最小权限边界** | 状态提示视图、错误恢复指引 | `NSOpenPanel` 路径规范校验、Read-Only Security-Scoped Bookmark 降权与异步撤销防竞态 | 开发 `.pkg` 只读检查器 **ParcelScope** 时，`NSOpenPanel` 默认赋予的临时权限是**可读可写**的；我们把面板调用和 URL 安全域原语隔离进 `ReceiptFolderResources` 协议，在拿到 URL 后先生成只读 Bookmark 再立刻 `stop` 面板隐式写权限（详见 [macOS App Sandbox 的授权防线](/posts/macos-app-sandbox-read-only-bookmark-atomic-replace/)） |
| **自定义文本 / 图形极限性能** | 常规富文本与静态列表 | 脱离系统排版瓶颈的自定义渲染与 GPU 管线 | 正如 Bitrig 团队为代码编辑流畅度直接下沉 Metal，一旦帧率预算被系统通用抽象吃满，换底层比硬调 SwiftUI Modifier 更省时间 |

对独立开发者和小团队而言，这条规律的启示很直接：**用 SwiftUI 赢下前 80% 的界面交付速度，但手里必须留着随时切回 AppKit 和 Foundation 底层原语的工程能力。** 那剩下的 20%，恰恰决定了你的 App 是“能跑的玩具”，还是“让人愿意留在 Dock 里的原生工具”。

---

## 三、Bitrig vs Xcode“亦敌亦友”：为什么 AI 越快，Radar 和 BRB 越不能省

围绕 AI 开发工具，最避不开的尖锐问题莫过于 Bitrig 如何面对 Xcode 内置 AI，以及苹果开发者圈常提的 **Sherlocking（被官方功能吞并）** 风险。

团队把 Bitrig 和 Xcode 的关系定性为“亦敌亦友（Frenemies）”：
- **Xcode 受限于硬件公司的年度发版节奏与审批链条**，重心必然放在编译器、构建系统与安全协议基建上；
- **Bitrig 切入的是 Xcode 之外的端到端交付缝隙**：从早期想法讨论、原型生成、AI 自动操控模拟器与真机、配置 CloudKit 权限，一路串到 App Store Connect 与 TestFlight，并且靠精简团队做到每周上线新能力。

这个判断，恰好能和我之前实测拆解 Xcode 27 二进制的结论拼成完整拼图。在 [拆解 Xcode 27 mcpbridge：Apple 没有用 swift-sdk，而是自研了一整套 MCP 栈](/posts/xcode27-mcpbridge-architecture/) 里，我通过导出 Mach-O 符号表确认：**Apple 在 Xcode 27 里连 JSON-RPC、MCP 语义层和参数解析都完全从零自研，架构重心全押在“stdio 代理 + XPC 后端 + 三层权限闸门”的确定性隔离上。**

两相对照，双方的生态分工一目了然：
- **Apple 守的是下层协议总线、沙盒信任与平台安全红线**——这部分慢一点反而是合理的，因为一旦失守就会波及整个生态；
- **外部工具与 Agent 工作流卷的是上层编排体验与迭代密度**——谁能让“想法 → 可验证构建 → 真机/沙盒回归 → 上架交付”的闭环更顺滑，谁就能在官方之外站稳脚跟。

但同样值得一线团队留意的，是 Bitrig 透露的内部工程纪律：

1. **全员 Dogfooding**：每天用 Bitrig 开发 Bitrig 自己，最痛的卡点立刻暴露在团队眼前；
2. **用 Linear 完整复刻 Apple Radar，并坚持每周开 BRB（Bug Review Board，缺陷审查委员会）**。

注意这组极具反差感的事实：**哪怕是押注 AI 编码、甚至 Matt 已经不再手敲 Git 命令的团队，在缺陷收敛与发布门禁上，依然死守着苹果最传统、最严苛的 BRB 纪律。**

这与我在 [从“手动写代码”到“委派给 Agent”：Xcode 生产环境真实工作流复盘](/posts/agentic-coding-workflow-retrospective/) 里记录的一线教训完全同构：当 Agent 把单次代码产出速度拉高数倍之后，真正的瓶颈立刻从“敲代码的速度”转移到了**“架构边界是否清晰、自动化回归是否确定、人工审查是否过载”**。如果放任 AI 自由生成 800 行无边界改动，最终买单的一定是无休止的线上回归。**AI 放大的是实现吞吐，而 Radar/BRB 式的确定性验证门禁，才是守住软件质量的底盘。**

---

## 四、暴论落地：从“大规模工业软件”走向“小众原生软件”

在聊到 AI 对未来软件形态的长期影响时，三位核心成员各自抛出了颇具代表性的判断：

- **Jacob Xiao**：软件形态正从服务大众的“大规模工业化软件”，转向高度定制化的**“个人专属软件”或垂直小众软件**；
- **Matt Ricketson**：他几乎不再手动敲 Git 命令、写 Commit 或整理 Release Notes，把这类机械工作流全面交给 AI Agent；
- **Betsy Langowski**：坦承自己原本并不享受手写代码，但 AI 工具让“把脑子里的想法直接做成能跑的软件”重新变得有趣。

站在 2026 年底回头看，Jacob 的预言对独立开发者来说并不是遥远的科幻，而是**正在发生的供给侧革命**。

过去，一个人很难同时维护多款高质量的原生 macOS 软件——单是跨进程通信、App Sandbox 边界测试、Safari 扩展联调、以及持续的发布与本地化流水线，就能把业余时间吃干抹净。因此只有融资充足的大厂才做得起“面面俱到的大众软件”，很多切口极窄、但高频刚需的专业工具长期无人问津，或者只剩下臃肿的 Electron 套壳。

如今情况变了：当 Agent 接管了大量样板实现、测试脚手架和 Git 琐事之后，**资深工程师的精力可以全部收敛到核心架构、状态机不变量和用户体验细节上**。拿我自己开发 macOS 公众号数据分析工具 **Fubiao** 的经历来说，最折腾人的根本不是画图表界面，而是 Safari 扩展弹窗随时销毁带来的跨进程状态卡死与乱序重放——借助 Swift Actor 三道认领校验和只读离线归档回放，单兵同样能把这种原本很脆弱的跨进程链路做成可确定回归的原生工具（详见 [Safari 扩展与 macOS 宿主的状态同步](/posts/safari-extension-macos-deterministic-state-sync-replay/)）。

换句话说，AI 并没有消灭原生工程的价值；相反，它把**“按苹果级工程标准，做极致克制的小众原生软件”**的边际成本打到了个人开发者足以承受的区间。

---

## 五、这套思路的落地样本：我维护的三款 macOS 原生小众工具

上面聊到的“混合技术栈下沉”、“最小权限与确定性测试”以及“面向细分痛点的小众原生软件”，并不只是看完视频后的纸面推演。过去半年，我沿着这套工程原则先后在 Mac App Store 上架了三款定位极度垂直的纯原生工具，每一款都对应一个明确的高频痛点：

- **[Levelory（层迹）](https://apps.apple.com/app/id6797350200){:target="_blank" rel="noopener"}**（[官网介绍](https://levelory.rbbtsn0w.me){:target="_blank" rel="noopener"}）：基于 **Swift 6 + AppKit** 打造的本地优先智能剪贴板。主打 0.5 秒高密度扫视、毫秒呼出的 Quick Paste、连续表单录入的顺序粘贴队列、离线图片 OCR 搜索，以及自动排除密码管理器的[零云端隐私与 Data Protection Keychain 设计](/posts/mac-clipboard-security-local-first/)。
- **[ParcelScope（安装包检查器）](https://apps.apple.com/app/id6821906122){:target="_blank" rel="noopener"}**（[产品主页](https://parcelscope.rbbtsn0w.me/zh/){:target="_blank" rel="noopener"}）：面向 macOS 开发者与安全审阅者的离线 `.pkg` 与系统回执透视工具。核心边界全部落在[只读 App Sandbox 与 Security-Scoped Bookmark 降权](/posts/macos-app-sandbox-read-only-bookmark-atomic-replace/)上，打开前即可离线核查包内文件清单、签名与安装收据健康状态。
- **[Fubiao: Creator Analytics & AI](https://apps.apple.com/app/id6801544241){:target="_blank" rel="noopener"}**：结合 Safari 扩展与 macOS 原生宿主的创作者数据分析工具。所有数据落在本地 SQLite，通过 Swift Actor 状态协调与只读离线回放保证跨进程采集稳定，适合公众号创作者长期复盘阅读与互动数据。

如果你也在用 SwiftUI、AppKit 和 AI Agent 打磨自己的 Apple 平台作品，欢迎在评论区聊聊你的技术栈边界——你是在什么节点决定从 SwiftUI 下沉到 AppKit/UIKit 的？

---

*参考来源：[Swiftsonic 2026 — SwiftUI Co-Creators & Bitrig Team Q&A (YouTube)](https://www.youtube.com/watch?v=52w9DESr6J0){:target="_blank" rel="noopener"}、[SE-0289: Result Builders](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0289-result-builders.md){:target="_blank" rel="noopener"}、[SE-0257: Eliding Commas from Multiline Expression Lists](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0257-elide-comma.md){:target="_blank" rel="noopener"}。*
