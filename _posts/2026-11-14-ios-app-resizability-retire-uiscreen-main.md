---
layout: post
title: "还在用 UIScreen.main 算布局？iOS 可调整窗口的迁移与验证"
date: 2026-11-14 09:00:00 +0800
categories: [Engineering, iOS]
tags: [ios, swift, uikit, app-resizability, stage-manager, architecture]
description: "拆解 UIScreen.main.bounds 在分屏与动态窗口下的失效原因，梳理 UIKit 容器尺寸、iOS 17/18 trait 更新、安全区、Scene 生命周期及存量代码分批迁移方案。"
image:
  path: /assets/img/post/ios-app-resizability/cover.png
  alt: "iOS 动态窗口与 App Resizability 布局改造示意"
---

过去很长一段时间里，不少 iOS 项目都默认 App 会独占整块屏幕，习惯直接拿 `UIScreen.main.bounds` 来算卡片宽度、弹窗位置，甚至当作全局常量写进工具类里。一旦页面进入 iPad 分屏、台前调度（Stage Manager）或自由缩放窗口，这套假设就会立刻失效——物理屏幕的宽高不再等于当前窗口的可用空间，算出来的元素很容易直接越界裁切。

按照 [Apple TN3192](https://developer.apple.com/documentation/technotes/tn3192-migrating-your-app-from-the-deprecated-uirequiresfullscreen-key) 的指引，原本靠全屏兼容模式兜底的应用也需要逐步适配窗口尺寸变化。换句话说，无论是否涉及新形态设备，把布局依据从“物理屏幕”迁回“当前容器”，已经是 UIKit 工程绕不开的基本功。

本文从尺寸来源、显示倍率、排版断点、安全区和 Scene 生命周期五个环节梳理具体改法，并给出存量项目的分批迁移思路。

## 一、把“物理屏幕”和“容器尺寸”拆开

老代码里最常见的问题，是把两种用途完全不同的信息都绑在了 `UIScreen.main` 上：

```swift
let screenWidth = UIScreen.main.bounds.width
let itemWidth = (screenWidth - 32) / 2
let scale = UIScreen.main.scale
```

一旦脱离固定全屏，这两项读取会分别在不同场景下出问题：

- **布局宽度失真**：窗口只占屏幕一部分时，按主屏幕宽度算出来的卡片或弹层会超出容器边界。
- **像素倍率错配**：窗口被拖到外接显示器时，当前屏幕和主屏幕的像素倍率可能不一致，继续读 `UIScreen.main.scale` 会导致 1px 细线发虚或位图尺寸对不上。

归根结底，布局代码只认一条边界：**谁消费尺寸，就从离自己最近的容器拿上下文**。视图内部优先依托 `bounds`、安全区和 Auto Layout；脱离视图层的纯布局计算函数，则直接由调用方把容器几何信息传进来。

改造过程中有一个常见的“假迁移”误区——把 `UIScreen.main` 换成下面这种全局遍历 `connectedScenes` 找 `keyWindow` 的写法：

```swift
@MainActor
func calculateCardLayout() -> CGRect {
    guard let window = UIApplication.shared.connectedScenes
        .compactMap({ $0 as? UIWindowScene })
        .flatMap({ $0.windows })
        .first(where: { $0.isKeyWindow }) else {
        return .zero
    }
    return window.bounds
}
```

这段代码看着去掉了 `UIScreen.main`，但本质上还是在全局里盲猜“当前属于哪个窗口”。多 Scene 同时活跃时，搜出来的 `keyWindow` 很可能和调用方毫无关系。既然布局函数只需要知道容器有多宽，显式通过参数传入反而最干净，也更好写单元测试：

```swift
func calculateCardLayout(in containerBounds: CGRect) -> CGRect {
    let effectiveWidth = max(0, containerBounds.width - 32)
    return CGRect(x: 16, y: 0, width: effectiveWidth / 2, height: 120)
}
```

这里用 `max(0, ...)` 兜了个底：窗口刚初始化还没完成首次布局，或者被拖得很窄时，`bounds.width` 可能小于边距，提前做好下界保护能避免算出负宽度。实际业务里的列间距、最大列宽等约束，同样按传入的容器尺寸推导即可。

## 二、像素倍率改读 `traitCollection`，注意 iOS 17 与 18 的分界

在自定义视图里画 1px 细线或做像素对齐时，用 `traitCollection.displayScale` 替换 `UIScreen.main.scale`。下面这段示例展示了如何在 iOS 17 及以上订阅倍率变化，同时兼容更早的系统版本：

```swift
class CanvasNodeView: UIView {
    override init(frame: CGRect) {
        super.init(frame: frame)
        if #available(iOS 17.0, *) {
            registerForTraitChanges([UITraitDisplayScale.self]) { (self: Self, _) in
                self.refreshBorder()
            }
        }
        refreshBorder()
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    func refreshBorder() {
        let scale = traitCollection.displayScale
        layer.borderWidth = scale > 0 ? (1.0 / scale) : 1.0
    }

    // Fallback for deployment targets earlier than iOS 17.
    override func traitCollectionDidChange(_ previousTraitCollection: UITraitCollection?) {
        guard #unavailable(iOS 17.0) else { return }
        super.traitCollectionDidChange(previousTraitCollection)
        if traitCollection.displayScale != previousTraitCollection?.displayScale {
            refreshBorder()
        }
    }
}
```

迁移 trait 逻辑时，有两个相邻的系统版本边界经常被混在一起：

- **iOS 17**：正式废弃 `traitCollectionDidChange(_:)`，推出基于具体 trait 类型的 `registerForTraitChanges`，精准订阅关心的属性变化。
- **iOS 18**：进一步引入了自动 trait 追踪（Automatic Trait Tracking）。按 Apple 的 [layoutSubviews()](https://developer.apple.com/documentation/uikit/uiview/layoutsubviews()) 与 [draw(_:)](https://developer.apple.com/documentation/uikit/uiview/draw(_:)) 文档，在布局或绘制方法里直接读取当前视图的 trait 时，UIKit 会自动记录依赖并在变化时触发对应刷新。

所以如果项目的最低版本已经抬到 iOS 18+，把 `displayScale` 的读取放进 `layoutSubviews()` 或 `draw(_:)` 就省去了手动订阅；但如果还要覆盖 iOS 17，显式调用 `registerForTraitChanges` 依然不可少。

## 三、看可用空间定排版，不再假设安全区对称

### 用几何条件替代设备物理方向

分屏环境下，哪怕设备本身横向摆放，App 分到的窗口也完全可能是一条细长竖栏。如果还拿 `UIDevice.current.orientation` 决定切不切双栏，窄窗口里强行塞进横屏布局，界面很快就会挤乱。

更稳妥的做法是根据当前视图的宽高比和 Size Class 切换布局（下面示例中的两个 `apply…Layout()` 代表业务自己的排版逻辑）：

```swift
override func viewWillLayoutSubviews() {
    super.viewWillLayoutSubviews()

    let isWide = view.bounds.width > view.bounds.height
    let isRegularWidth = traitCollection.horizontalSizeClass == .regular

    if isWide && isRegularWidth {
        applySplitTwoColumnLayout()
    } else {
        applySingleColumnFeedLayout()
    }
}
```

这套判断给出了通用的空间条件，但能不能真正排下双栏，最终还是要看页面内容本身的最小宽度——例如带侧边栏和表单的详情页，往往比纯信息流需要更宽的断点。

### 分别处理四边安全区

单屏竖拿时左右安全区常常相等，老代码很容易图省事只取一侧当对称边距：

```swift
// Pitfall: reusing the left inset for both horizontal edges.
let horizontalPadding = view.safeAreaInsets.left
```

一旦遇到分屏停靠、侧滑手势区或非对称窗口边框，左右两侧的 `safeAreaInsets` 很可能不再一致。使用 Auto Layout 时直接把约束挂到 `safeAreaLayoutGuide` 上就能自动适配；手写 frame 的页面，则要在 `viewSafeAreaInsetsDidChange()` 中分别读取上、下、左、右四个方向的缩进并重排。

## 四、把窗口归属交回 `UIWindowScene`，顺带核对启动屏

根据 [Apple TN3192](https://developer.apple.com/documentation/technotes/tn3192-migrating-your-app-from-the-deprecated-uirequiresfullscreen-key)，`UIRequiresFullScreen` 从 iPadOS 26 起已经标为废弃。升级到 iOS 27 及以上 SDK 后，即使 `Info.plist` 里仍然写着 `UIRequiresFullScreen = YES`（且没有通过 `UIRequiresFullScreenIgnoredStartingWithVersion` 指定在 27 或更早版本忽略它），系统在用户拖完窗口边缘松手后，依然会把 Scene 离散调整到新的尺寸。这种兼容模式和完整支持连续缩放虽然表现不同，但“应用永远固定全屏”这个前提已经不成立了。

转向 Scene 生命周期后，窗口应当基于系统回调传入的 `UIWindowScene` 来构建，而不再用 `UIScreen.main.bounds` 初始化（`MainViewController` 为业务根控制器示意）：

```swift
class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else { return }

        let window = UIWindow(windowScene: windowScene)
        window.rootViewController = MainViewController()
        self.window = window
        window.makeKeyAndVisible()
    }
}
```

当然，真正把老项目从 `AppDelegate.window` 迁到多 Scene，还要配套补齐 `Info.plist` 里的 `UIApplicationSceneManifest` 和会话状态恢复，不只是改这一行初始化代码。

另一个容易在提审阶段踩到的坑是启动屏配置。按 [Apple TN3208](https://developer.apple.com/documentation/technotes/tn3208-preparing-your-apps-launch-screen-to-meet-app-store-requirements) 的要求，使用 iOS 27 或更高版本 SDK 构建并上传 App Store Connect 时，系统会检查 `Info.plist` 是否包含受支持的动态启动屏声明（如 `UILaunchStoryboardName` 或 `UILaunchScreen`），缺少对应配置会直接导致上传被拒。

## 五、存量老项目怎么分批拆

一个维护多年的工程往往散落着上百处 `UIScreen.main`，拉大分支一口气全改风险太高。更务实的做法是先止血、再分级清理：

1. **先拦住新增依赖。** 在 `.swiftlint.yml` 里加入自定义规则，防止团队一边拆老代码、一边又写出新的全局屏幕调用。因为正则规则默认会扫描配置范围内的全部文件，老项目落地时建议配合增量文件列表或基线（baseline）来只拦新增：

```yaml
custom_rules:
  no_uiscreen_main:
    name: "Avoid UIScreen.main"
    regex: "UIScreen\\.main"
    message: "Use view bounds, displayScale, or explicit container geometry."
    severity: error
  no_uidevice_orientation:
    name: "Avoid UIDevice.current.orientation for Layout"
    regex: "UIDevice\\.current\\.orientation"
    message: "Use container geometry and size classes for layout."
    severity: warning
```

2. **按风险优先级分批清存量。** 先改最容易出现视觉裁切的模块——列表 cell、自定义弹窗、底部半屏面板；再回头给脱离视图层的布局工具函数补齐容器参数。每改完一个模块，就在目标尺寸下直接验完合并。
3. **给真正的硬件查询留出出口。** 并不是所有 `UIScreen` 访问都没有理由——比如读取当前屏幕的最高刷新率 `maximumFramesPerSecond` 时，改从 `view.window?.windowScene?.screen` 获取，并单独处理视图尚未挂入窗口时的空值情况，避免在业务代码里到处引用 `.main`。

把这类静态规则放到本地和早期检查阶段，可以用极低成本挡掉大部分回流问题（相关实践可参考 [Apple 项目的 CI 成本控制](/posts/cost-aware-apple-ci-design/)）。不过静态扫描只能揪出可疑调用，页面在缩放过程中到底会不会重叠、裁切，最终还是要靠真机和模拟器验证。

## 六、迁移验收清单

收尾测试时，可以按这张表逐项核对：

| 排查项 | 旧假设 | 验收重点 |
| :--- | :--- | :--- |
| 可用尺寸 | 主屏幕宽度等于页面宽度 | 列表、弹窗、面板随当前容器实时重排 |
| 显示倍率 | 主屏幕倍率适用于所有视图 | 跨屏或倍率变化后，细线与位图渲染正常 |
| 排版条件 | 设备横放就切双栏 | 窄窗口及最小内容宽度下都有合适布局 |
| 安全区 | 左右内边距始终对称 | 四边缩进变化后无内容遮挡或错位 |
| 窗口归属 | 全局只维护一个主窗口 | 每个 Scene 持有独立窗口与上下文 |

测试覆盖分屏、自由缩放、横竖屏切换以及多窗口；如果业务面向外接显示器，再补一轮跨屏倍率测试。除了盯着有没有裁切和 Auto Layout 约束报错，也别漏掉检查缩放后的滚动位置（SwiftUI 场景下如何保持阅读锚点可参考 [SwiftUI 尺寸重排下的滚动位置保持](/posts/swiftui-scrollposition-reflow-nsitemprovider-drop/)）和按钮点击热区（自动化回归中的 `isHittable` 校验边界可参考 [确定性 Apple UI 测试与环境隔离](/posts/deterministic-apple-ui-testing-isolation-architecture/)）。
