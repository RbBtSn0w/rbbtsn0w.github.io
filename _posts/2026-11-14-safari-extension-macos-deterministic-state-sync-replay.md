---
layout: post
title: "Safari 扩展与 macOS 宿主的状态同步：任务认领、异步清理与离线回放"
date: 2026-11-14 00:00:00 +0800
categories: [Engineering, Apple]
tags: [macos, safari-extension, swift, concurrency, actor, architecture, replay]
description: "剖析 Safari 扩展与 macOS 宿主通过 Native Messaging 同步状态时的典型难题，梳理任务认领三道校验、超时退出、无死锁异步测试与只读离线回放方案。"
image:
  path: /assets/img/post/safari-extension-macos-deterministic-state-sync-replay/cover.png
  alt: "Safari 扩展与 macOS 原生宿主跨进程状态同步与离线回放结构"
cover: "/assets/img/post/safari-extension-macos-deterministic-state-sync-replay/cover.png"
article_type: news
mermaid: true
---

开发 macOS 公众号数据分析工具 [Fubiao](https://apps.apple.com/app/id6801544241){:target="_blank" rel="noopener"} 时，整条采集链路横跨两个独立的运行环境：**Safari 扩展**运行在浏览器里，负责从后台页面采集数据快照；**macOS 原生主 App** 运行在独立进程里，负责把快照写进本地 SQLite 并做分析。两者靠苹果提供的 `Native Messaging` 互传 JSON 消息。

刚上手时很容易把 `Native Messaging` 当成普通的接口调用，但在真实浏览器里很快会遇到两类让人头疼的故障：

1. **指令打到了错的页面**：扩展刚向主 App 汇报“当前页面断连，需要恢复采集”，消息还在管道里排队，用户顺手切到了另一个标签页，主 App 发回来的恢复动作就会落到错误的页面上。
2. **弹窗一关，主 App 永远干等**：用户点开浏览器扩展弹窗（Popup）触发了操作，随后点了一下页面空白处关掉弹窗。挂在弹窗里的回调瞬间销毁，主 App 收不到回执，如果没有超时退路，整个同步状态就会一直卡在“进行中”。

这篇文章拆解 Fubiao 解决这类跨进程同步问题的三块核心设计：**怎么用认领校验和超时退出锁死恢复状态**、**怎么在自动化测试里避免并发清理死锁**，以及**怎么用只读离线回放把偶发乱序稳定复现出来**。（文中 Swift 片段只保留核心机制，省去了项目内部类型定义与部分错误处理。）

## 一、为什么 Safari 扩展和 macOS 主 App 很难步调一致

Safari 扩展跑在 WebKit 沙盒里，macOS 主 App 跑在原生进程里，中间隔着异步消息管道。真正麻烦的并不是消息发丢，而是两端对“现在处于什么状态”的认知永远有时间差：

- **页面上下文随时失效**：浏览器里的标签页切换、页面跳转完全由用户驱动，主 App 收到消息并开始处理时，消息里描述的页面可能已经不是当前页了。
- **Popup 生命周期极短**：扩展弹窗只要失去焦点就会被系统销毁，任何指望弹窗常驻并回传结果的设计，在真实使用中都非常脆弱。

为了把职责划清，整个链路拆成了两段：线上运行时，由主 App 里的 `ConnectorRecoveryCoordinator`（一个 Swift Actor）统一调度恢复动作并落库；排查乱序故障时，则把抓取到的数据导出为归档包，交给 `CaptureReplaySession` 在脱离浏览器的隔离环境里重放。

```mermaid
%% caption: Safari 扩展与 macOS 原生宿主的跨进程边界
flowchart LR
    Tab["当前标签页 DOM"] --> Ext["Safari 扩展<br/>Background / Popup"]
    Ext <-->|"Native Messaging"| Coord["ConnectorRecoveryCoordinator<br/>(主 App 恢复协调器)"]
    Coord --> Store["SQLite 持久化库"]
    Archive["只读抓取归档"] --> Replay["CaptureReplaySession<br/>(离线回放)"]
    Replay --> Isolated["临时隔离存储"]
```

## 二、给恢复动作上三道锁：认领校验与超时退出

要防止指令发重或发错页面，不能靠扩展和主 App 各自猜状态，必须由主 App 里的 `ConnectorRecoveryCoordinator` 充当唯一“守门员”。它用 Swift Actor 串行管理恢复状态，每次要下发恢复动作前，先在一段**不含 `await`** 的同步代码里连过三道校验，全部通过才占用 `inFlight`（进行中）槽位：

1. **`tabId` 一致**：确认消息对应的标签页，就是主 App 当前盯住的目标标签页，排除用户刚切走页面的旧消息；
2. **`revision`（状态版本号）一致**：确认这条请求不是几秒前过期的旧状态快照；
3. **`inFlight` 为空**：确认当前没有正在跑的恢复动作，避免同一时间发出两条指令互相冲突。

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

这里有一个 Swift 并发里极容易忽略的细节：**检查条件和写 `self.inFlight` 之间绝不能夹着 `await`**。如果校验完先去异步写 SQLite 再占位，Actor 在挂起期间就会放进下一条请求，导致两条恢复动作同时通过校验。实际落地时，如果后续持久化需要 `await`，应当在内存中先占住槽位、校验 `evidenceToken`，一旦写库失败再把槽位释放回去。

```mermaid
%% caption: 基于标签页与版本号校验的任务认领时序
sequenceDiagram
    autonumber
    participant Ext as "Safari 扩展"
    participant Coord as "RecoveryCoordinator"
    participant Store as "SQLite"
    participant Engine as "恢复执行器"

    Ext->>Coord: "claimRecovery(tabId, revision, token)"
    Coord->>Coord: "同步校验 tabId / revision / inFlight"
    alt "页面已切换、版本过期或已有任务在跑"
        Coord-->>Ext: "拒绝认领并丢弃"
    else "三项校验全部通过"
        Coord->>Store: "记录本次认领"
        Coord->>Engine: "下发恢复动作"
    end
```

另外，主 App 记住的标签页状态天然略滞后于浏览器。主 App 放行只代表这条请求符合“主 App 已知的最新状态”，扩展执行侧在真正操作页面 DOM 之前，依然要再核对一次当前标签页是否匹配。

### 弹窗关掉、回执永远不回来怎么办？

如果用户刚发起动作就点空白处关掉了 Popup，主 App 永远等不到成功回执，`inFlight` 就会一直被占着，后续所有恢复请求都会被挡在门外。

解法是给 `inFlight` 加上明确的超时退出窗口。下面这段代码以 10 秒为例：每次读取状态快照时顺带检查当前任务是否超时；一旦超时，立刻清空 `inFlight` 释放槽位、标记失败，并把该动作的 ID 记进 `completedActions`：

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

把超时动作 ID 放进 `completedActions` 非常关键——万一那条“失联”的旧回执在 20 秒后突然迟到了，回执入口只要查一遍 `completedActions`，就能直接丢弃，不会把新一轮任务的状态冲乱。实际工程中还需要补齐三处配套：如果上层没有定期读取 `snapshot(now:)`，需要额外挂一个超时定时器；`completedActions` 要设容量上限或淘汰窗口避免无限增长；此外，宿主超时并不代表浏览器里的旧脚本已经自动停掉，重试前执行侧仍需核对动作版本，防止新旧操作同时改同一个页面。

## 三、测试踩坑：别在同步回调里拿信号量硬等异步清理

恢复状态机写好后，在编写自动化回归测试时，我们遇到了第二个很隐蔽的问题。

为了验证“主 App 刚读完待恢复任务，连接会话突然失效”这个边界，测试需要在同步回调 `onReadRecoveryJobs` 里立刻让运行环境停机。最直觉、但也最危险的写法，是在回调里塞一个 `DispatchSemaphore` 去死等异步清理函数 `deactivate()`：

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

这段代码在单跑时可能偶尔通过，放到并发环境下就会毫无征兆地卡死。原因在于 `gate.wait()` 直接堵死了当前线程：只要 `deactivate()` 内部恰好要切回这条线程、或者需要争抢被当前线程占住的锁与并发线程池槽位，整个测试就会陷入死锁。

把“立刻让会话失效”和“异步释放底层资源”拆成两步，问题就迎刃而解了：同步回调里只做轻量的线程安全状态切换（`runtime.revokeSession()`），把真正需要 `await` 的资源清理留给外层测试代码按正常异步流程收尾：

```swift
jobs.onReadRecoveryJobs = {
    runtime.revokeSession()
}

let snapshot = await service.recoverySnapshot(configuration: configuration)
XCTAssertEqual(jobs.recoveryResumeCount, 0)
XCTAssertEqual(snapshot.nextAction, .confirmTask)
await runtime.deactivate()
```

排查这类偶发卡死时，先抓一份线程堆栈就能一眼看清是谁在等谁。关于 Swift 6 下并发隔离与避免阻塞协作线程池的更多细节，可以参考 [Swift 6 数据隔离与 Sendable 实践](/posts/swift-6-strict-concurrency-traps/)。

## 四、偶发乱序怎么查？脱离浏览器做只读离线回放

跨进程通信最折磨人的是偶发乱序——用户反馈某次抓取的数据顺序不对，开发者在 Xcode 里连着 Safari 单步调试却怎么都复现不出来。

`CaptureReplaySession` 的思路很简单：**把排查和浏览器解耦**。直接把抓取现场导出成 `.fubiao-archive` 归档包，脱离 Safari 浏览器，在本地重复跑同一套数据导入和查询链路。只要排序规则是确定的，同一个归档包跑一百次都会得到完全一致的结果（当然，如果要精确还原浏览器当初的原始到达顺序，还得在采集阶段就打上递增序号，回放本身无法凭空补出未记录的调度细节）。

### 两个时间戳打架时，如何定出稳定顺序

每条采集记录同时带有两个时间：**任务完成时间** `completedAt` 和 **快照到达主 App 的时间** `snapshotArrivedAt`。受浏览器调度和管道抖动影响，先完成的任务未必先到达主 App；如果两条记录的完成时间刚好相同，还容易把同一份报告里的数据打散。

为此，`ReplayTaskComparator` 规定了清晰的三级递增排序规则——先比完成时间，相等再按来源报告 ID（`sourceReportId`）归组，最后才比到达时间：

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

如果业务上三个字段全相等时先后顺序仍会影响结果，就再补一个稳定的主键兜底；另外跨进程传输时间戳时要统一序列化精度，避免过粗的截断把原本有先后的两条记录压成同一秒。

### 源归档只读，回放写入彻底隔离

拿真实用户归档做本地回放调试时，最怕手滑把测试数据写回线上库或破坏原始归档。Fubiao 的做法是把两条路径物理拆开：**源归档文件强制只读打开，回放产生的所有派生状态全部写进临时隔离库**，并在回归测试里直接校验源归档字节前后零改动。关于本地工具如何守住只读与最小权限边界，还可以对照参考 [本地 MCP Server 的安全边界设计](/posts/safe-local-mcp-server-architecture/)。

## 五、跨进程状态同步最该守住的 5 个检查点

如果你也在做 Safari Web Extension 与 macOS 原生 App 的协同开发，上线前可以顺着这 5 个核心场景逐项核对：

| 检查点 | 重点覆盖场景 | 预期行为 |
| :--- | :--- | :--- |
| **任务认领** | 切走标签页、旧版本号消息、重复发起恢复 | 同步拒绝无效请求，绝不覆盖当前 `inFlight` 占位 |
| **回执超时** | Popup 被关掉、回执超时、旧回执迟到 | 超时后自动释放槽位，迟到回执被 `completedActions` 拦截 |
| **测试并发** | 读取任务中途强制撤销会话 | 回调内只做同步状态标记，异步停机留给外层 `await` 不死锁 |
| **离线回放** | 乱序到达、时间戳相同、重复重放 | 三级排序保住报告归属，多次重放结果完全一致 |
| **读写隔离** | 回放过程中触发数据写入 | 源归档文件保持零字节改动，写入全部落在临时隔离库 |

---

* 🍎 **Mac App Store 官方下载**：如需体验上文介绍的 Safari 数据捕获与纯本地分析工作流，可前往 Mac App Store 下载 [Fubiao: Creator Analytics & AI](https://apps.apple.com/app/id6801544241){:target="_blank" rel="noopener"}。
