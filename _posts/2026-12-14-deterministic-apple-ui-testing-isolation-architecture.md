---
layout: post
title: "别急着让 AI Agent 自动跑 XCUITest：0 用例假绿灯、isHittable 空点与桌面隔离实战"
date: 2026-12-14 10:00:00 +0800
categories: [Xcode, Tools]
tags: [xcuitest, xcodebuild, macos, ios, ui-testing, flaky-tests, swift, pasteboard, ai-agent]
description: "把 XCUITest 交给 CI 或后台 AI Agent 跑，最怕 0 用例假绿灯、动画期点空和剪贴板被覆盖。本文按排查优先级梳理五道确定性隔离做法，附 Swift 与 Python 示例。"
image:
  path: /assets/img/post/deterministic-apple-ui-testing-isolation-architecture/cover.png
  alt: "UI 测试隔离机制：枚举验真、isHittable 等待与桌面剪贴板归属保护"
mermaid: true
---

如果你试过把回归测试交给 Xcode 27 里的 AI Agent，或者让 Claude Code / Codex 在后台跑 `xcodebuild test`，大概率已经见过让人血压飙升的一幕：Agent 改完代码，跑了一遍命令，看到退出码是 `0`，立刻兴冲冲地宣布“All UI tests passed”。你随手点开日志一看，Test Plan 过滤写歪了，**实际执行用例数是 0**。

另一种反过来的折磨同样常见：侧边栏动画还没收完，`waitForExistence` 就过了，下一步点击落了个空，Agent 以为业务代码出了 Bug，开始对着正常页面一顿乱改；如果你测的还是 macOS 应用，后台测试进程还会顺手抢走你正在敲代码的窗口焦点，把你刚 `Cmd+C` 的内容覆盖掉。

我的判断很直接：**在把 0 用例验真、`isHittable` 等待和环境隔离补齐之前，把 XCUITest 全权交给 CI 或后台 Agent 跑，反而会制造更多假信心。** 把不依赖真实界面的逻辑校验尽量下沉到 [Swift Testing 单元测试](/posts/swift-testing-macro-migration-guide/) 之后，留给 XCUITest 的那批核心交互路径，可以用下面五道边界稳住。

可以先按这张对照表快速定位你团队目前最常踩哪一类坑：

| 常见现场 | 真正原因 | 优先处理方式 |
| :--- | :--- | :--- |
| CI 或 Agent 报绿灯，漏测却上了线 | Scheme / Test Plan 枚举出 0 个用例，退出码仍可能为 0 | 跑前用 `xcodebuild -enumerate-tests` 校验 JSON |
| 截图里按钮明明在，点击却报找不到或没反应 | 过渡动画期间元素已在层级里，但 `isHittable` 仍为 `false` | 用 `XCTNSPredicateExpectation` 等 `isHittable`，先截图再断言 |
| 模拟器偶发抖动，一次失败重跑十几分钟 | iPhone / iPad 全量串行重跑 | 按设备家族拆分 + `xcresulttool` 只重试失败用例 |
| 日常 `Cmd+U` 误触发相册写入或真实网络请求 | 带副作用的用例缺少显式开关与设备绑定 | 默认 `XCTSkip`，开启后强校验 `SIMULATOR_UDID` |
| 本地跑 macOS UI 测试时焦点乱跳、剪贴板被清空 | 多个测试进程和开发者共用同一块桌面与 `NSPasteboard.general` | 进程内 `flock` 互斥锁 + `changeCount` 归属恢复 |

## 拦住“0 用例假绿灯”：别只看 `xcodebuild` 退出码

无论人跑还是 Agent 跑，最危险的从来不是红灯，而是**没跑用例却亮了绿灯**。改过 Scheme 名字、调过 Test Plan 过滤条件，或者 `-only-testing` 里拼错了一个 Target 名，`xcodebuild` 都可能安静地以 `0 tests executed` 收场。

一个成本很低的保险，是在真正拉起模拟器之前，先用 `xcodebuild test -enumerate-tests` 输出一份分层 JSON。这一步不启动应用、几秒钟就能跑完，只核对三件事：枚举过程没有报错、筛出来的 Target 确实是目标 Target、最终用例总数大于零。

```bash
xcodebuild test -enumerate-tests \
  -workspace Demo.xcworkspace \
  -scheme DemoUITests \
  -destination 'platform=macOS' \
  -test-enumeration-style hierarchical \
  -test-enumeration-format json \
  -test-enumeration-output-path /tmp/ui-enumeration.json
```

配合几十行 Python 校验脚本挂在 CI 或 Agent 的测试命令前面：

```python
import json
from pathlib import Path

def count_cases(node: dict) -> int:
    if node.get("kind") == "test":
        return 1
    return sum(count_cases(child) for child in node.get("children", []))

def verify_enumeration(json_path: Path, expected_target: str) -> int:
    report = json.loads(json_path.read_text(encoding="utf-8"))
    errors = report.get("errors", [])
    if errors:
        raise RuntimeError(f"Test enumeration reported errors: {errors}")

    total = 0
    for plan in report.get("values", []):
        for target in plan.get("children", []):
            cases = count_cases(target)
            if cases and target.get("name") != expected_target:
                raise RuntimeError(f"Unexpected target {target.get('name')!r}, expected {expected_target!r}")
            total += cases

    if total == 0:
        raise RuntimeError(f"Enumerated 0 test cases for {expected_target}")
    return total
```

只要这一关拦住，拼错选择器或空跑的改动在起步阶段就会直接报错，顺带也建议把 UI 回归和性能回归拆进不同的 Scheme，避免互相串台。

## `waitForExistence` 过了却点不到：等 `isHittable`，先截图再断言

iOS 和 macOS UI 测试里排第一的偶发失败，几乎都长同一个样子：侧边栏刚收起、弹窗刚滑出，或者窗口刚做完缩放（多窗口与动态尺寸下的布局刷新边界，之前在 [iOS 可调整窗口的迁移与验证](/posts/ios-app-resizability-retire-uiscreen-main/) 里也拆解过），代码里写了一句 `XCTAssertTrue(button.waitForExistence(timeout: 5))`，紧接着调 `button.tap()` / `button.click()`，结果随机报错。

问题在于，无障碍节点树（Accessibility Hierarchy）往往比命中测试（Hit Testing）更新得早半拍。控件已经挂在树上了，但动画还没落稳或者上方遮罩尚未退场，此刻它的 `isHittable` 仍然是 `false`。

对需要真正点击的控件，直接用 `XCTNSPredicateExpectation` 等 `isHittable` 就绪，并养成一个救命习惯——**把窗口截图放在断言之前**：

```swift
import XCTest

extension XCTestCase {
    @MainActor
    func waitUntilHittable(
        _ elements: [XCUIElement],
        in window: XCUIElement,
        attachmentName: String,
        timeout: TimeInterval = 5,
        file: StaticString = #filePath,
        line: UInt = #line
    ) {
        let expectation = XCTNSPredicateExpectation(
            predicate: NSPredicate { _, _ in
                elements.allSatisfy(\.isHittable)
            },
            object: nil
        )
        let result = XCTWaiter.wait(for: [expectation], timeout: timeout)

        let attachment = XCTAttachment(screenshot: window.screenshot())
        attachment.name = attachmentName
        attachment.lifetime = .keepAlways
        add(attachment)

        XCTAssertEqual(result, .completed, "Elements did not become hittable: \(attachmentName)", file: file, line: line)
    }
}
```

开启 `continueAfterFailure = false` 时，如果把截图写在 `XCTAssertEqual` 后面，一旦超时失败根本走不到截图那一行。反过来先留存现场再断言，就算在 CI 上偶发失败，点开 `.xcresult` 也能一眼看清当时是不是被弹窗或未收起的侧边栏挡住了；如果是 macOS 测试，启动后别忘了先调一次 `app.activate()` 把窗口拉到前台。

## 管住高代价用例：设备预检与只重跑失败项

当移动端 UI 套件越攒越大，两类成本问题会很快冒头。

一类是带真实系统副作用的用例——向相册写入照片、唤起 App Clip 卡片、请求真实测试接口。这类用例默认就不该在日常 `Cmd+U` 里执行，但反过来，专门跑验收时如果漏配了环境变量，也不能静默跳过假装测过。最干脆的分界线是：**没开显式开关一律 `XCTSkip`；开了开关之后，缺少夹具文件或者模拟器 UDID 对不上都直接硬失败**：

```swift
import XCTest

struct PreparedDeviceFixture: Decodable {
    let scenario: String
    let simulatorUDID: UUID

    static func load(scenario: String, optInKey: String) throws -> Self {
        let env = ProcessInfo.processInfo.environment
        guard env[optInKey] == "1" else {
            throw XCTSkip("Skipped \(scenario); set \(optInKey)=1 to run.")
        }
        guard let currentUDID = env["SIMULATOR_UDID"].flatMap(UUID.init(uuidString:)),
              let path = env["UI_TEST_FIXTURE_PATH"], path.hasPrefix("/") else {
            throw FixtureError.missingEnvironment
        }
        let data = try Data(contentsOf: URL(fileURLWithPath: path))
        let fixture = try JSONDecoder().decode(Self.self, from: data)
        guard fixture.scenario == scenario, fixture.simulatorUDID == currentUDID else {
            throw FixtureError.deviceOrScenarioMismatch
        }
        return fixture
    }

    enum FixtureError: Error {
        case missingEnvironment
        case deviceOrScenarioMismatch
    }
}
```

把事先清理好状态的模拟器 UDID 写进夹具 JSON 并与运行时的 `SIMULATOR_UDID` 比对，就能确保有写入副作用的测试不会误伤其他模拟器。至于内购界面流，直接绑定本地 `.storekit` 配置文件在进程内走完交易即可，尽量别让 UI 测试去赌苹果沙盒网络。

另一类开销来自多设备矩阵的粗暴重试。把 iPhone 和 iPad 用例混进同一次 `xcodebuild` 调用时，哪怕只有一个横屏用例因为模拟器冷启动抖了一下，整套重跑也得再烧掉十几分钟——在按分钟计费的托管机器上尤其明显（关于构建机选型与成本分流，可参考 [成本敏感型 Apple CI 架构](/posts/cost-aware-apple-ci-design/)）。

先用 `build-for-testing` 产出一份 `.xctestrun`，按 iPhone、iPad 设备家族各自固定一台模拟器并行执行 `test-without-building`（开跑前用 `xcrun simctl list devices available --json` 校验传入的 UDID 确实属于对应家族）。万一某台模拟器退出码非零，直接用 `xcresulttool` 把失败方法捞出来，拼成 `-only-testing` 只重跑失败的那几个：

```python
import json
import subprocess

def collect_failed_cases(xcresult_path: str, bundle_name: str) -> list[str]:
    raw = subprocess.check_output(
        ["xcrun", "xcresulttool", "get", "test-results", "tests", "--path", xcresult_path],
        text=True,
    )
    report = json.loads(raw)
    failed: set[str] = set()

    def walk(node: dict) -> None:
        if node.get("nodeType") == "Test Case" and node.get("result") == "Failed":
            ident = node.get("nodeIdentifier", "").removesuffix("()")
            if ident:
                failed.add(f"{bundle_name}/{ident}")
        for child in node.get("children", []):
            walk(child)

    for root in report.get("testNodes", []):
        walk(root)

    if not failed:
        raise RuntimeError(f"{xcresult_path} exited non-zero but recorded no failed Test Case nodes")
    return sorted(failed)
```

上面字段对齐的是 `xcresulttool get test-results tests` 当前默认的 `0.5.0` JSON Schema（可通过 `--schema` 查看本机版本）。最后那句空列表报错非常关键：如果上一轮 `xcodebuild` 退出码非零，结果包里却捞不出任何 `Failed` 节点，通常说明测试宿主在启动阶段就崩了，必须直接报错终止，绝不能误判成“无需重试、通过”。

## 如果你也在跑 macOS 桌面 UI 测试：进程锁与剪贴板归属

前面三节对 iOS 和 macOS 都通用；如果你还要在开发机上跑 macOS 桌面 UI 测试（尤其是一边自己干活、一边让后台 Agent 跑回归），还得补上桌面互斥和剪贴板两道锁。

在 macOS 上，所有 UI 测试进程共享当前登录用户的同一块屏幕和同一个 WindowServer。只在 Shell 启动脚本里加锁挡不住你在 Xcode 里随手按 `Cmd+U`，直接把非阻塞文件锁放进 XCTest 进程内部更稳妥：

```swift
import XCTest

enum DesktopTestLock {
    static let descriptor: Result<Int32, Error> = Result {
        let path = "/private/tmp/com.example.uitest.desktop.\(getuid()).lock"
        let fd = open(path, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, S_IRUSR | S_IWUSR)
        guard fd >= 0 else {
            throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO)
        }
        guard flock(fd, LOCK_EX | LOCK_NB) == 0 else {
            let code = POSIXErrorCode(rawValue: errno) ?? .EIO
            close(fd)
            if code == .EWOULDBLOCK {
                throw BusyError()
            }
            throw POSIXError(code)
        }
        return fd
    }

    struct BusyError: LocalizedError {
        var errorDescription: String? {
            "Another desktop UI test process is currently holding the session lock."
        }
    }
}
```

在基类 `setUpWithError()` 里读取一次 `try DesktopTestLock.descriptor.get()`，`static let` 只初始化一次且在进程存活期内不关闭文件描述符，连用例之间的切换空隙也能稳稳罩住。这里用 `LOCK_NB`（非阻塞）是为了撞车时当场报错，免得默默排队跟着前一个卡死的会话一起超时；加上 `O_NOFOLLOW` 则能防止锁路径被换成符号链接。当然，这把锁只约束同样接入它的测试进程，拦不住你测试中途手动点鼠标。

至于剪贴板，如果测试只涉及应用内编辑框，最干净的做法是在测试模式下把读写注入到独立命名的 `NSPasteboard(name:)`（并拦截原生文本框的 `Cmd+C` / `Cmd+V` 路由过去），完全不碰 `.general`。如果测的就是跨应用粘贴，就绕不开 `NSPasteboard.general`——此时千万别盲目“跑前备份、跑后覆盖写回”，否则你在测试运行期间自己 `Cmd+C` 的代码会被 `tearDown` 一巴掌盖没。

写入测试数据时顺手挂一个自定义 Pasteboard Type 标记并记下 `changeCount`，恢复前先确认当前剪贴板内容是不是还归这次测试所有：

```mermaid
sequenceDiagram
    autonumber
    participant Dev as 开发者日常操作
    participant Fix as TestPasteboard
    participant PB as NSPasteboard.general

    Fix->>PB: 读取初始快照 (changeCount = 41)
    Fix->>PB: 写入测试文本 + 自定义 marker (changeCount = 42)
    Dev->>PB: 测试运行中手动 Cmd+C (changeCount = 43, 无 marker)
    Fix->>PB: tearDown 核对 changeCount 与 marker
    Note over Fix,PB: 既非 42 也不含当前 token，放弃恢复以保护开发者新复制的内容
```

对应的辅助封装并不复杂：

```swift
import AppKit

@MainActor
final class TestPasteboard {
    private let board: NSPasteboard
    private let markerType = NSPasteboard.PasteboardType("com.example.ui-test.marker")
    private let token = Data(UUID().uuidString.utf8)
    private let snapshot: [NSPasteboardItem]
    private var ownedChangeCount: Int?

    init(board: NSPasteboard = .general) {
        self.board = board
        self.snapshot = (board.pasteboardItems ?? []).map { item in
            let copy = NSPasteboardItem()
            for type in item.types {
                if let data = item.data(forType: type) {
                    copy.setData(data, forType: type)
                }
            }
            return copy
        }
    }

    func write(_ string: String) {
        let item = NSPasteboardItem()
        item.setString(string, forType: .string)
        item.setData(token, forType: markerType)
        board.clearContents()
        board.writeObjects([item])
        ownedChangeCount = board.changeCount
    }

    func restoreIfOwned() {
        let stillOwned = (board.changeCount == ownedChangeCount)
            || (board.data(forType: markerType) == token)
        guard stillOwned else { return }

        board.clearContents()
        if !snapshot.isEmpty {
            board.writeObjects(snapshot)
        }
    }
}
```

只要中途有别的应用改写过通用剪贴板，`changeCount` 就会推进、自定义标记也会被清掉，`restoreIfOwned()` 会安静跳过。如果复制动作来自无法附带自定义标记的系统控件，可以改用带随机后缀的哨兵字符串，仅当文本完全匹配时才认领 `ownedChangeCount`。

---

如果手头时间有限，不需要一次全套上线：先把 `isHittable` + 断言前截图加进最常飘红的页面，再给 CI 补上 `-enumerate-tests` 空跑检查，通常半天就能砍掉最冤枉的那批假失败和假绿灯。

顺便想了解一下，你们团队现在的 XCUITest 跑在哪个阶段？评论区直接回个字母就行：

- **A.** 基本不写，靠单元测试 + 提测前手点
- **B.** 写了，但 CI 上经常飘红，大家已经习惯手动点 Retry 或暂时跳过
- **C.** 已经稳定进了 PR 门禁，甚至开始让 AI Agent 后台自动跑了

如果你踩过更离谱的 `xcodebuild` 假绿灯或模拟器抽风现场，也欢迎贴在评论区。下一篇你更想看哪一个方向：**1. 让 AI Agent 直接读取 `.xcresult` 截图定位 UI 布局 Bug**，还是 **2. iOS 27 多窗口与折叠屏的自动化验收怎么搭**？留言告诉我，呼声高的先写。
