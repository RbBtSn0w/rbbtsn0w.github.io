---
layout: post
title: "Safari 扩展与 macOS 宿主的状态同步：任务认领、异步清理与离线回放"
date: 2026-11-14 00:00:00 +0800
categories: [Engineering, Apple]
tags: [macos, safari-extension, swift, concurrency, actor, architecture, replay]
description: "剖析 Safari 扩展与 macOS 宿主通过 Native Messaging 同步状态时的典型难题，梳理任务认领校验、回执超时退出、同步撤销与异步清理分工，以及离线回放的排序和读写隔离。"
image:
  path: /assets/img/post/safari-extension-macos-deterministic-state-sync-replay/cover.png
  alt: "Safari 扩展与 macOS 原生宿主跨进程状态同步与离线回放结构"
cover: "/assets/img/post/safari-extension-macos-deterministic-state-sync-replay/cover.png"
article_type: news
mermaid: true
---

用 Safari Web Extension 搭配 macOS 原生宿主进程做工具时，跨进程通信往往比预期脆弱得多。扩展在浏览器里发出一条消息，等它穿过 `Native Messaging` 管道到达 Swift 宿主时，用户可能已经切到别的标签页，发起动作的 Popup 也可能早已关闭。

如果恢复逻辑只盯着消息体本身，很容易把动作打到错的页面上，或者因为死等一条永远不会回来的回执而让整个状态机停摆。[Fubiao](https://apps.apple.com/app/id6801544241){:target="_blank" rel="noopener"} 的这套改造围绕三个核心环节展开：任务认领绑定页面上下文、测试边界拆分同步撤销与异步清理、抓取归档在只读与隔离环境里离线回放。文中 Swift 片段用于说明核心机制，省去了项目内部类型定义、持久化细节和部分错误处理。

## 一、为什么不能把 Native Messaging 当成普通请求

Safari 扩展跑在 WebKit 沙盒里，原生宿主跑在独立的 macOS 进程里，中间隔着异步 JSON 管道。真正让人头疼的不是消息丢失，而是两端的状态节奏完全不同步：

- **页面状态随时可能漂移**：扩展刚采集完当前页的上下文信息，用户切走标签页或页面发生重定向，等宿主排队处理到这条消息时，它对应的页面上下文已经过时了。
- **Popup 生命周期极短**：只要任务依赖 Popup 里的回调，用户点一下浏览器空白处关掉弹窗，挂在里面的请求和回调瞬间中断，宿主如果不设超时退路，就会一直卡在“进行中”。

```mermaid
%% caption: Safari 扩展与 macOS 原生宿主的跨进程边界
flowchart LR
    Tab["当前标签页 DOM"] --> Ext["Safari 扩展<br/>Background / Popup"]
    Ext <-->|"Native Messaging"| Coord["ConnectorRecoveryCoordinator<br/>(Swift Actor)"]
    Coord --> Store["SQLite 持久化库"]
    Archive["只读抓取归档"] --> Replay["CaptureReplaySession"]
    Replay --> Isolated["隔离回放存储"]
```

## 二、把校验和占位锁进同一次认领

为了堵住并发状态错位，`ConnectorRecoveryCoordinator` 通过 Swift Actor 串行管理恢复状态。下发任何恢复动作前，先在一段不含 `await` 的同步临界区里先完成三项校验，全部通过后再占用 `inFlight` 状态槽位：

1. 消息携带的 `tabId` 和宿主当前记录的目标标签页一致；
2. `revision` 与宿主当前版本号一致；
3. 当前没有尚未结束的 `inFlight` 动作。

```swift
public actor ConnectorRecoveryCoordinator {
    private var inFlight: RecoveryAction?
    private var completedActions: Set<String> = []
    private var actionFailed: Bool = false
    private var currentRevision: Int = 0
    private var activeTabId: Int?

    public func claimRecovery(
        tabId: Int,
        revision: Int,
        evidenceToken: String
    ) throws -> RecoveryClaim {
        guard tabId == self.activeTabId else {
            throw RecoveryError.tabMismatch(expected: self.activeTabId, actual: tabId)
        }
        guard revision == self.currentRevision else {
            throw RecoveryError.staleRevision(current: self.currentRevision, requested: revision)
        }
        guard self.inFlight == nil else {
            throw RecoveryError.claimInFlight(actionId: self.inFlight!.id)
        }

        let claim = RecoveryClaim(
            id: UUID().uuidString,
            tabId: tabId,
            revision: revision,
            token: evidenceToken
        )
        self.inFlight = RecoveryAction(claim: claim, issuedAt: .now)
        return claim
    }
}
```

落地到生产实现时，除了这段内存里的核对与占位，还要补上 `evidenceToken` 的有效性验证以及落盘持久化——尤其要注意落盘一旦经过 `await`，挂起期间的状态重入以及写库失败后的占位释放都要一并兜住。

```mermaid
%% caption: 基于标签页与代际校验的任务认领时序
sequenceDiagram
    autonumber
    participant Ext as "Safari 扩展"
    participant Coord as "RecoveryCoordinator"
    participant Store as "SQLite"
    participant Engine as "恢复执行器"

    Ext->>Coord: "claimRecovery(tabId, revision, token)"
    Coord->>Coord: "校验 tabId / revision / inFlight"
    alt "上下文过期或已有任务执行中"
        Coord-->>Ext: "拒绝认领并丢弃"
    else "校验通过"
        Coord->>Store: "持久化认领记录"
        Coord->>Engine: "分发恢复动作"
    end
```

另外有一个跨进程系统绕不开的事实：宿主手里的记录本身也可能略滞后于浏览器。认领通过只能说明消息符合宿主当下已知的状态，执行侧在真正改动页面前，依然要做最后一次页面核对。

### 回执丢失后怎么优雅退出

以 10 秒作为示例超时窗口，读取状态快照时一并检查并清理超时的 `inFlight`：释放槽位、记下失败状态，同时把动作 ID 收进 `completedActions`：

```swift
public func snapshot(now: Date = .now) -> ConnectorRecoverySnapshot {
    if let action = inFlight, now.timeIntervalSince(action.issuedAt) > 10.0 {
        inFlight = nil
        completedActions.insert(action.id)
        actionFailed = true
    }
    return ConnectorRecoverySnapshot(
        inFlight: inFlight,
        hasFailures: actionFailed,
        revision: currentRevision
    )
}
```

要让这套超时退出机制稳定生效，依赖三个配套条件：

- 清理绑在 `snapshot(now:)` 上，如果没有外层轮询，还得另挂独立的超时触发器；
- 回执入口必须查一遍 `completedActions`，否则超时 ID 放进去也挡不住迟到响应篡改新状态，同时给这个集合设好淘汰窗口或上限；
- 超时只代表宿主不再干等，并不保证浏览器里正在执行的旧动作已经中止——允许发起重试之前，执行侧还要核对动作代际或确认旧动作取消，防止新旧两次操作同时作用在同一页面上。

## 三、同步回调里不要拿信号量硬等异步清理

写恢复测试时，常常要模拟“刚读完恢复任务、会话就失效了”的时序。一个非常危险的捷径，是在同步回调里直接用 `DispatchSemaphore` 阻塞等待异步停机任务：

```swift
jobs.onReadRecoveryJobs = {
    let gate = DispatchSemaphore(value: 0)
    Task.detached {
        await runtime.deactivate()
        gate.signal()
    }
    gate.wait()
}
```

`gate.wait()` 会直接阻塞当前线程。一旦 `deactivate()` 正好要回到这条线程或争抢它占住的资源，又或者并发线程池槽位吃紧，整条测试就会陷入死锁。

把“立刻让会话失效”和“异步释放资源”拆成两步会清晰得多：同步回调里只调用具备线程安全边界的 `revokeSession()` 将状态标记为失效，真正的异步清理放到外层正常 `await`：

```swift
jobs.onReadRecoveryJobs = {
    runtime.revokeSession()
}

let snapshot = await service.recoverySnapshot(configuration: configuration)
XCTAssertEqual(jobs.recoveryResumeCount, 0)
XCTAssertEqual(snapshot.nextAction, .confirmTask)
await runtime.deactivate()
```

排查这类偶发卡死时，先抓取线程堆栈定位阻塞点，改完再按原复现条件反复跑几次确认。关于 Swift 6 下并发隔离的更多细节，可以参考 [Swift 6 数据隔离与 Sendable 实践](/posts/swift-6-strict-concurrency-traps/)。

## 四、用离线回放锁住事件顺序，同时隔开写入

跨进程状态机最难查的是偶发乱序。`CaptureReplaySession` 的思路，是直接读取导出的 `.fubiao-archive` 归档包，脱离 Safari 浏览器重跑数据采集与查询链路。它能按约定规则稳定重放归档里的事件；如果要还原原始到达顺序，还得在采集阶段记下稳定序号，没录进归档的浏览器调度细节没法靠回放凭空补出来。

### 为排序键补齐相等时的次级比较规则

每条记录同时带有任务完成时间 `completedAt` 和快照到达时间 `snapshotArrivedAt`。受浏览器调度和管道抖动影响，先完成的任务未必先到达，排序不能在两个时间字段间含糊切换；遇到时间完全相等时，还要保持同一来源报告的归属关系。

下面的比较器按完成时间、报告 ID、到达时间三级递增排序：

```swift
public struct ReplayTaskComparator {
    public static func areInIncreasingOrder(_ lhs: ReplayEvent, _ rhs: ReplayEvent) -> Bool {
        if lhs.completedAt != rhs.completedAt {
            return lhs.completedAt < rhs.completedAt
        }
        if lhs.sourceReportId != rhs.sourceReportId {
            return lhs.sourceReportId < rhs.sourceReportId
        }
        return lhs.snapshotArrivedAt < rhs.snapshotArrivedAt
    }
}
```

如果三个字段全相等、且先后顺序确实会影响最终结果，就再加一个持久稳定的区分键；若业务上等价，把这一前提写明即可。此外，跨进程摘要里的时间戳统一好序列化格式和精度能消除格式差异，但截断精度本身不会消除采集误差，还可能把原本微小的先后差掩盖掉。

### 源归档只读，派生状态写进临时隔离库

拿真实归档跑回放调试，最忌讳误将测试数据写回线上库或日常配置。把只读源连接和临时隔离库彻底拆开，并在回归测试里断言源归档字节没有发生任何改动，读写边界最清晰。本地沙盒与最小权限边界的更多讨论，见 [本地 MCP Server 的安全边界设计](/posts/safe-local-mcp-server-architecture/)。

## 五、验收应聚焦核心行为，而非只看用例数量

这套跨进程同步和离线回放机制，核心要验清楚下面五块边界：

| 边界 | 覆盖场景 | 预期结果 |
| :--- | :--- | :--- |
| 任务认领 | 旧 revision、标签页切换、重复认领 | 拒绝无效动作，不覆盖当前占位 |
| 回执处理 | Popup 关闭、回执超时、响应迟到 | 等待按预期退出，迟到响应不篡改新状态 |
| 测试调度 | 读取任务期间撤销会话 | 停止恢复动作，异步清理正常完成 |
| 离线回放 | 时间戳相等、到达乱序、重复运行 | 保持报告归属，顺序和派生结果稳定一致 |
| 存储隔离 | 回放期间触发写入 | 源归档零改动，写入只落在隔离库 |

用例总数能说明套件规模，却替代不了行为覆盖本身。整理验证结论时，把覆盖场景、对应版本和实际运行结果一并写清；如果涉及偶发卡死，再补上复现条件和重复压测次数。

---

* 🍎 **Mac App Store 官方下载**：如需体验上文介绍的 Safari 数据捕获与纯本地分析工作流，可前往 Mac App Store 下载 [Fubiao: Creator Analytics & AI](https://apps.apple.com/app/id6801544241){:target="_blank" rel="noopener"}。
