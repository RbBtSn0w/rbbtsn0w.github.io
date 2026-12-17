---
layout: post
title: "macOS App Sandbox 的授权防线：Read-Only Bookmark 降权、撤销竞态与单文件原子替换"
date: 2026-11-30 10:00:00 +0800
categories: [Tools, Project]
tags: [macos, app-sandbox, security-scoped-bookmark, nsopenpanel, nssavepanel, swift, foundation]
description: "深入剖析 macOS App Sandbox 的三个隐蔽边界：如何对 NSOpenPanel 授权执行只读 Bookmark 降权与代际防竞态撤销、穿透 FileHandle 包装识别真实 POSIX 权限错误，以及借助 .itemReplacementDirectory 实现单文件原子覆盖。"
image:
  path: /assets/img/post/macos-app-sandbox-read-only-bookmark-atomic-replace/cover.png
  alt: "macOS App Sandbox 最小权限边界：只读 Security-Scoped Bookmark 降权与单文件原子替换架构"
mermaid: true
---

在 macOS App Sandbox 下做文件读写，多数人以为接入 `NSOpenPanel`、拿到 URL 再包一层 `startAccessingSecurityScopedResource()` 就稳了。真正把应用放进真实系统目录和并发操作环境里，这套“能打开文件”的思路很快就会站不住脚。

最近在收口只读安装包检查工具 [ParcelScope](https://apps.apple.com/app/id6821906122){:target="_blank" rel="noopener"}（含核心库 `ParcelScopeInspection`）的沙盒边界时，连同日常在文件导出场景中容易踩中的保存面板覆盖陷阱，三类极具欺骗性的工程问题集中暴露出来：面板授权默认带写权限、用户异步撤销与 Foundation 错误包装掩盖真实状态，以及单文件覆盖时同目录写 `.tmp` 文件被沙盒拦死。下文前三节代码片段摘自 ParcelScope 的实际 Swift 实现（省略了部分 UI 绑定与周边配置细节），第四节则以基于 Apple Foundation 文档整理的通用示意代码阐明单文件原子替换方案。

## 一、为什么“能打开文件”不等于“沙盒边界安全”

### 1. 最小权限原则下的三个真实切面

从开发者的直觉来看，用户亲手在系统面板里选了路径，App 拿到授权之后照常读写即可。但在 App Sandbox 与 Powerbox 的实际约束下，授权粒度、生命周期和错误信号往往和直觉对着干：

- **面板隐式赋予的读写权过宽**：`NSOpenPanel` 返回给沙盒进程的临时权限默认可读写。哪怕应用只需要扫描 `/private/var/db/receipts` 读取元数据，直接拿面板 URL 启动 `startAccessingSecurityScopedResource()`，进程就一直握着写入能力。
- **异步撤销竞态与 Cocoa 错误掩盖**：用户点开目录选择面板却还没确认时，如果设置页刚好触发了“撤销全部授权”，面板回调晚一步回来依然可能把新 Bookmark 写入磁盘。更麻烦的是，底层权限被收回后，`FileHandle` 有时会抛出包装过的 Cocoa 错误码，把原本的 `EACCES` 掩盖成一般读写异常；如果缓存逻辑只看 `lstat` 元数据不重新打开文件，程序甚至会放行已经失去权限的旧内容。
- **单文件保存面板不授权父目录**：通过 `NSSavePanel` 覆盖一个已存在的图片文件时，Powerbox 只放行那个目标文件本身，并不授予同一级目录下创建任意新文件的权限。沿用“同目录先写 `.tmp` 再 `rename`”的经典原子保存套路，在沙盒环境下第一步就会被拒。

### 2. 用协议边界隔离 AppKit 面板与授权所有权

这类沙盒问题的另一重难点在于极难自动化回归：真实的 `NSOpenPanel` 依赖窗口会话和 Powerbox 进程，单元测试里直接拉起系统弹窗既慢又不稳定。

ParcelScope 的做法是先把 AppKit 面板调用和 `URL` 安全域原语收拢到一层薄协议 `ReceiptFolderResources` 里，让授权管理器 `ReceiptFolderAccess` 专注管状态流转与持久化，把具体系统调用交给 `SystemReceiptFolderResources`：

```swift
@MainActor
protocol ReceiptFolderResources {
    func selectReceiptFolder(_ expected: URL) async -> ReceiptFolderSelection
    func selectXcode() -> ReceiptFolderSelection
    func isValidXcode(_ developerPath: String) -> Bool
    func bookmark(_ url: URL, options: URL.BookmarkCreationOptions) throws -> Data
    func resolve(_ data: Data) throws -> (url: URL, stale: Bool)
    func start(_ url: URL) -> Bool
    func stop(_ url: URL)
}
```

拆出这层协议后，Swift Testing 测试套件里的替身 `ResourceBoundary` 就能精确追踪每次调用：它分别记录 `panelGrants`（面板隐式读写授权计数）和 `readOnlyGrants`（降权后的只读授权计数），甚至能检查 `panelWasActiveDuringResolution`（解析只读 Bookmark 时面板授权是否已经关闭）以及 `unbalancedStops`（是否存在配对失衡的释放调用）。沙盒行为不再只能靠人肉点击复现，而是成了每次 CI 都能跑通的确定性契约。

## 二、Security-Scoped Bookmark 的精确降权与选择性撤销

### 1. NSOpenSavePanelDelegate 路径规范化与先停后启的 Read-Only 降权流

只读检查工具要做的第一道收敛，是在面板弹窗阶段就拦住错误目录，并在拿到 URL 后立刻把权限压回只读。

首先，实现 `NSOpenSavePanelDelegate` 的 `ReceiptFolderPanelValidator` 会在用户点击确认前校验选定路径。这里容易漏掉符号链接问题——比如 macOS 上 `/var/db/receipts` 实际指向 `/private/var/db/receipts`。直接比较字符串一定失败，必须两端统一走 `resolvingSymlinksInPath().standardizedFileURL.path` 做规范化比对。

面板放行后，关键一步在于 `activateReadOnly(_:key:)` 的调用顺序：

```swift
private func activateReadOnly(_ selected: URL, key: String) throws {
    let data: Data
    do {
        data = try resources.bookmark(selected, options: [.withSecurityScope, .securityScopeAllowOnlyReadAccess])
    } catch {
        resources.stop(selected)
        throw error
    }
    // End the panel's implicit write grant before resolving the restricted capability.
    resources.stop(selected)
    let (resolved, _) = try resources.resolve(data)
    guard Self.matches(resolved, expected: selected) else { throw AccessError.invalidBookmark }
    guard resources.start(resolved) else { throw AccessError.unavailableScope }
    let previous = activeURLs[key]
    activeURLs[key] = resolved
    store(data, key: key)
    if let previous { resources.stop(previous) }
}
```

这段顺序背后有明确的工程考虑：必须先基于面板返回的 `selected` 生成带 `.securityScopeAllowOnlyReadAccess` 标志的 Bookmark，**紧接着**调用 `resources.stop(selected)` 彻底结束面板带来的隐式读写授权，再去 `resolve` Bookmark 并 `startAccessingSecurityScopedResource()`。而且一旦其中任何一步失败，都不会覆盖 `activeURLs[key]` 或 `UserDefaults` 里原本可用的旧授权，同时把失败路径上的临时作用域清理干净。

```mermaid
sequenceDiagram
    autonumber
    participant UI as "调用方 (ViewModel)"
    participant Gate as "ReceiptFolderAccess"
    participant Panel as "NSOpenPanel + Validator"
    participant Scope as "Sandbox Security Scope"

    UI->>Gate: "request(expectedPath)"
    Note over Gate: "快照 generation = receiptRevocationGeneration"
    Gate->>Panel: "beginSheetModal (校验 standardizedFileURL)"
    Note over UI,Gate: "若等待期间用户点击撤销，generation 变更"
    Panel-->>Gate: "返回隐式读写 URL"
    alt "generation 已失效或用户取消"
        Gate->>Scope: "stopAccessingSecurityScopedResource(panelURL)"
        Gate-->>UI: "返回 false（放弃激活）"
    else "代际一致且路径匹配"
        Gate->>Scope: "bookmarkData([.withSecurityScope, .securityScopeAllowOnlyReadAccess])"
        Gate->>Scope: "stop(panelURL) 释放面板读写权"
        Gate->>Scope: "resolve(data) -> start(resolvedURL) 开启只读作用域"
        Gate-->>UI: "持久化 Bookmark 并返回 true"
    end
```

### 2. receiptRevocationGeneration 代际令牌：阻断面板未决期间的幽灵激活

因为系统面板是异步挂起的（`await panel.beginSheetModal(for: window)`），等待用户选择的几秒甚至十几秒里，应用其他入口可能已经改变了授权意图——例如用户在设置窗口点了“撤销回执访问”，或者同时发起了第二次目录请求。

在异步通信和状态同步场景里，凡是跨越 `await` 挂起点且会修改共享状态的流程，单靠布尔锁往往不够；这种跨挂起点的代际令牌与状态防抖机制，与此前在[Safari 扩展与 macOS 宿主的状态同步：任务认领、异步清理与离线回放](/posts/safari-extension-macos-deterministic-state-sync-replay/)中处理跨进程任务认领时的思路一脉相承。`ReceiptFolderAccess` 在 `request(_:)` 里采用了“重入守卫 + 代际 UUID”双保险：

```swift
@discardableResult
func request(_ expectedPath: String) async throws -> Bool {
    guard !isSelectingReceiptFolder else { return false }
    isSelectingReceiptFolder = true
    defer { isSelectingReceiptFolder = false }

    let generation = receiptRevocationGeneration
    let expected = URL(fileURLWithPath: expectedPath, isDirectory: true)
    let selection = await resources.selectReceiptFolder(expected)
    guard let url = selection.url else { return false }
    guard selection.accepted, generation == receiptRevocationGeneration else {
        resources.stop(url)
        return false
    }
    guard Self.matches(url, expected: expected) else {
        resources.stop(url)
        throw AccessError.wrongFolder(expectedPath)
    }
    try activateReadOnly(url, key: expected.path)
    return true
}
```

只要 `revokeReceiptAccess()` 被调用过一次，`receiptRevocationGeneration` 就会刷新为一个新的 `UUID()`。等异步面板终于返回时，哪怕用户点了确认，`generation == receiptRevocationGeneration` 也会立刻拦截掉这次迟到的激活，并及时释放面板带回来的 `url`。

此外，在应用冷启动调用 `restore()` 恢复历史 Bookmark 时，如果遇到 `stale == true`（系统提示 Bookmark 陈旧需要重签），重写磁盘持久化一旦抛出异常，也必须立刻调用 `resources.stop(url)` 释放刚刚启动的作用域，避免在进程里留下状态不一致的残留权限。

### 3. 按后缀域精确回收授权并保留异构 Bookmark

沙盒应用往往不止向用户要过一个目录的权限。在 ParcelScope 里，同一张 `UserDefaults` 字典 `receiptFolderBookmarks.v1` 既保存了安装包回执目录（`/private/var/db/receipts` 等），也保存了用户授权保留的完整版 `Xcode.app` 路径。

如果撤销回执权限时粗暴地 `removeObject(forKey: storageKey)`，用户先前选好的 `Xcode.app` 授权就会被连带抹掉。更稳妥的写法是按路径域做精确过滤：

```swift
@discardableResult
func revokeReceiptAccess() -> Bool {
    receiptRevocationGeneration = UUID()
    var bookmarks = defaults.dictionary(forKey: storageKey) ?? [:]
    let storeSuffixes = ReceiptStoreSnapshot.paths(volume: "/")
    // Legacy bookmarks are keyed by path, including stores on volumes that may be offline.
    let receiptPaths = Set(bookmarks.keys).union(activeURLs.keys).filter { path in
        storeSuffixes.contains { path.hasSuffix($0) }
    }
    guard !receiptPaths.isEmpty else { return false }

    for path in receiptPaths {
        if let url = activeURLs.removeValue(forKey: path) { resources.stop(url) }
        bookmarks.removeValue(forKey: path)
    }
    if bookmarks.isEmpty {
        defaults.removeObject(forKey: storageKey)
    } else {
        defaults.set(bookmarks, forKey: storageKey)
    }
    return true
}
```

这里有两个容易被忽略的细节：一是把 `bookmarks.keys` 和 `activeURLs.keys` 取并集，确保内存态和磁盘态同步清理；二是用 `ReceiptStoreSnapshot.paths(volume: "/")` 做 `hasSuffix` 匹配，这样即便用户之前授权的是某块已经拔掉的外置硬盘上的回执目录（例如 `/Volumes/Backup/private/var/db/receipts`），依然能一并撤掉，同时完整留下 `/Applications/Xcode.app` 的授权。本地授权管理与敏感凭据存储共享同一条底层原则，即不同数据域的边界应当清晰可撤，这一设计取舍在[为什么剪贴板历史必须本地优先？解读 Levelory 的隐私与 Data Protection Keychain 设计](/posts/mac-clipboard-security-local-first/)中也有专门拆解。

## 三、穿透 Cocoa 包装与 TOCTOU：让底层权限拒绝无处遁形

### 1. 拆包 NSUnderlyingErrorKey：区分 EACCES、ENOENT 与磁盘布局异常

权限管住了，报错同样不能含糊。很多工具一旦读取回执目录失败，UI 上就笼统弹出一句“请授予目录访问权限”。如果实际上只是某个子文件在扫描中途被安装器删掉了（`ENOENT`），或者目录根本不是合法结构，把用户反复引导去开 `NSOpenPanel` 只会制造困惑。

在 `ParcelScopeInspection` 的 `ReceiptStoreSnapshot` 里，`FileHandle` 和 Foundation 文件 API 在读取受限文件时，外层抛出的 Cocoa 错误码并不总是能直接反映原因——同一个拒绝访问场景，外层有时包的是通用 Cocoa 读错，真正的 `EACCES` 或 `EPERM` 藏在 `userInfo[NSUnderlyingErrorKey]` 里。为此，需要先把底层 `NSPOSIXErrorDomain` 拆出来再归类：

```swift
func diagnoseReadFailure(
    _ error: Error, at path: String, message: String, fallback: ReceiptDiagnostic.Kind = .unreadableStore
) {
    if case .changedDuringRead? = error as? ReceiptReadError {
        diagnose(.changedDuringRead, path, message)
        return
    }
    let reportedError = error as NSError
    // FileHandle can wrap a read failure with a misleading Cocoa error code.
    let failure: NSError
    if let underlying = reportedError.userInfo[NSUnderlyingErrorKey] as? NSError,
       underlying.domain == NSPOSIXErrorDomain {
        failure = underlying
    } else {
        failure = reportedError
    }
    switch (failure.domain, failure.code) {
    case (NSPOSIXErrorDomain, Int(EACCES)), (NSPOSIXErrorDomain, Int(EPERM)),
         (NSCocoaErrorDomain, NSFileReadNoPermissionError):
        diagnose(.accessDenied, path, message)
    case (NSPOSIXErrorDomain, Int(ENOENT)),
         (NSCocoaErrorDomain, NSFileReadNoSuchFileError), (NSCocoaErrorDomain, NSFileNoSuchFileError):
        diagnose(.changedDuringRead, path, message)
    default:
        diagnose(fallback, path, message)
    }
}
```

到了上层 `PackageListViewModel`，`classifyReceiptIssue(_:)` 会进一步结合当前卷的回执存储路径和 `ReceiptFolderAccess.shared.hasActiveAccess(to:)` 做联合判断：只有诊断里确实出现 `.accessDenied`、对应路径属于已知回执库，且当前应用尚未持有该路径的活跃访问权时，界面才把状态标成 `.permissionRequired(store)` 并开放“允许访问”按钮；否则就准确提示文件在读取期间发生变更（`.changedDuringRead`）、格式不支持（`.unsupportedLayout`）或读取不完整（`.unreadable`）。而在 `allowReceiptAccess()` 异步授权返回后，还会再次校验 `selectedVolume == volume`，防止用户切卷后把前一个卷的错误或刷新覆盖到新界面。

核心包 `InspectionSafetyTests` 中的 `malformedStorePathDoesNotIndicateAccessDenial` 和 `deniedReceiptFilesIdentifyTheirReadFailure` 两个测试直接验证了这条分流规则：把父路径篡改成普通文件再拼子目录时，必须报错为 `.unreadableStore` 而非 `.accessDenied`；而把 `.bom` 和 `.plist` 权限改成 `0` 时，两条诊断必须精确落回 `.accessDenied`。

### 2. 缓存复用前的强制重开与 fstat/lstat 指纹核验

为了避免每次刷新都全量解析成百上千个 `.bom` 文件，`ReceiptStoreSnapshot` 内部维护了一个只属于当前 `Reader` 实例的 `validatedBOMs` 缓存。但这里藏着一个经典的安全漏洞：在 macOS 上，目录列表和 `lstat` 元数据有时在权限收回后依然可见，如果仅凭“文件指纹没变”就直接返回缓存结果，就等于绕过了沙盒撤权。

```swift
let handle = try FileHandle(forReadingFrom: URL(fileURLWithPath: child))
defer { try? handle.close() }
var opened = stat()
guard fstat(handle.fileDescriptor, &opened) == 0, fingerprint(opened) == fingerprint(item) else {
    throw ReceiptReadError.changedDuringRead
}
let header = try handle.read(upToCount: 32) ?? Data()
let cached = previous?.validatedBOMs[child]
let paths: Set<String>
if header.count == 32, header.prefix(8) == Data("BOMStore".utf8),
   cached?.fingerprint == fingerprint(item), let cached {
    // Reuse parsing only inside this reader, after reopening the same unchanged file.
    // Revoked access must still fail, even when metadata remains visible.
    paths = cached.paths
} else {
    var data = header
    data.append(try handle.readToEnd() ?? Data())
    paths = try ReceiptBOMInventory(data: data).paths
}
guard fstat(handle.fileDescriptor, &opened) == 0, fingerprint(opened) == fingerprint(item) else {
    throw ReceiptReadError.changedDuringRead
}
```

这段读写逻辑把两个原则落实到位：第一，每次观测必须真实执行 `FileHandle(forReadingFrom:)` 并成功读出 32 字节 `"BOMStore"` 文件头，拿到内核级读句柄之后才允许命中解析缓存；第二，在打开后与读取后各做一次 `fstat`，把文件描述符的 `st_dev:st_ino:st_mode:st_size:st_mtimespec:st_ctimespec` 指纹与扫描时的 `lstat` 结果核对一遍，彻底封堵“先检查再打开”（TOCTOU）窗口里的文件替换。这种对路径规范化与 fail-closed 只读边界的坚持，与我们在[打造高防御性本地 MCP Server：Apple 平台安全沙盒与授权实践](/posts/safe-local-mcp-server-architecture/)中落地的零信任网关是一致的。

## 四、NSSavePanel 单文件覆盖的原子替换模式

### 1. 为什么同目录 .tmp 文件会撞上沙盒权限墙

把视角从“只读”切回“写入”。在桌面端文件导出场景里，为了防止写入一半崩溃把用户原文件毁掉，惯常的做法是在输出文件旁边建一个临时文件，写完校验无误后再原地替换。

这套逻辑在用户通过 `NSOpenPanel` 选定**整个输出目录**时完全跑得通——沙盒已经授予了目录内新建兄弟文件的权限。但切换到**单文件保存**（`NSSavePanel`）并覆盖已有文件时，情况变了：Powerbox 只把用户勾选的那个目标文件路径放进沙盒白名单。此时再去 `destination.deletingLastPathComponent()` 下创建一个新的隐藏临时文件，沙盒会直接拒绝写入。

```mermaid
flowchart LR
    subgraph Old["传统写法: 同目录兄弟临时文件"]
        O1["NSSavePanel 仅授权 destination"] --> O2["尝试写入同级目录 .tmp"]
        O2 -->|"未授权父目录新建文件"| O3["Sandbox 拒绝写入"]
    end

    subgraph New["改进方案: .itemReplacementDirectory 同卷原子替换"]
        N1["NSSavePanel 授权目标文件 destination"] --> N2["url(for: .itemReplacementDirectory, appropriateFor: destination)"]
        N2 --> N3["写入同卷系统替换暂存目录"]
        N3 --> N4["完整性校验与解码验真"]
        N4 -->|"Darwin.rename 同卷原子切换"| N5["安全覆盖 destination（失败不损原文件）"]
    end
```

### 2. 借助 .itemReplacementDirectory 完成同卷校验与 Darwin.rename

解法就藏在 Foundation 专门为安全原子替换准备的 [FileManager.url(for:in:appropriateFor:create:)](https://developer.apple.com/documentation/foundation/filemanager/url%28for%3Ain%3Aappropriatefor%3Acreate%3A%29) 里。只要把 `appropriateFor` 指向目标 `destination`，传入 `.itemReplacementDirectory`，系统就会在与目标文件**同一卷**的位置创建一个沙盒内可写的隔离暂存目录，既不需要父目录的任意写权限，又能保证后续重命名在同一文件系统内原子完成。以下为基于 Foundation 文档整理的通用示意实现（省略了具体业务异常类型与异步取消衔接）：

```swift
enum ExportError: Error {
    case unreadableOutput
}

func atomicallyReplaceExportedImage(
    from temporaryOutput: URL,
    to destination: URL,
    replacingExisting: Bool
) throws {
    let accessStarted = destination.startAccessingSecurityScopedResource()
    defer { if accessStarted { destination.stopAccessingSecurityScopedResource() } }

    let files = FileManager.default
    // A save panel grants access only to the selected destination, not arbitrary sibling files.
    let replacementDirectory = replacingExisting
        ? try files.url(for: .itemReplacementDirectory, in: .userDomainMask, appropriateFor: destination, create: true)
        : nil
    let candidate = (replacementDirectory ?? destination.deletingLastPathComponent())
        .appendingPathComponent(".export-staging-\(UUID().uuidString).\(destination.pathExtension)")
    defer { try? files.removeItem(at: replacementDirectory ?? candidate) }

    try files.copyItem(at: temporaryOutput, to: candidate)
    guard let imageSource = CGImageSourceCreateWithURL(candidate as CFURL, nil),
          CGImageSourceCreateImageAtIndex(imageSource, 0, nil) != nil else {
        throw ExportError.unreadableOutput
    }

    if replacingExisting {
        // Same-volume rename is atomic, leaving the original file intact if staging fails.
        guard Darwin.rename(candidate.path, destination.path) == 0 else {
            throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO)
        }
    } else {
        try files.moveItem(at: candidate, to: destination)
    }
}
```

这条链路里有三个环环相扣的保护点：

1. **按场景分流**：`replacingExisting == true`（由保存面板选定已有目标的覆盖路径）走 `.itemReplacementDirectory` + `Darwin.rename`；用户授权了父目录的新建导出（`replacingExisting == false`）则保留 `files.moveItem`，遇到同名竞态目标时会直接报错拒绝意外覆盖。
2. **先验真再切换**：候选文件拷贝进同卷暂存目录后，先通过 `CGImageSourceCreateWithURL` 与 `CGImageSourceCreateImageAtIndex` 验证文件完整可读，最后一步才调 `Darwin.rename`。哪怕拷贝或校验中途失败，`defer` 也会整目录清理暂存区，用户原文件完好无损。
3. **同卷保证原子性**：之所以强调 `appropriateFor: destination`，是因为跨卷无法执行 POSIX `rename(2)`；放在同卷替换目录里，`Darwin.rename` 只做一次目录项指针切换，不会在覆盖瞬间出现半截文件。

## 五、macOS 沙盒文件权限工程检查清单

在实际落地 macOS 沙盒的文件读写与授权模块时，可以用下面这张对照表做一次上线前自检：

| 边界切面 | 防御机制 | 规避的典型故障 | 验证方法 |
| :--- | :--- | :--- | :--- |
| **面板权限收敛** | `.securityScopeAllowOnlyReadAccess` 建 Bookmark 后先 `stop` 面板 URL 再 `resolve` | 只读工具长期持有 `NSOpenPanel` 隐式读写权限 | 协议注入替身校验 `panelGrants` 清零后再启用 `readOnlyGrants` |
| **异步撤销竞态** | `receiptRevocationGeneration` 代际令牌 + `isSelectingReceiptFolder` 守卫 | 面板弹出期间点击撤销，确认后幽灵激活旧请求 | 测试在 `select` 回调前触发撤销，断言返回 `false` 且无持久残余 |
| **异构授权隔离** | 按路径后缀域精确筛选释放，同时覆盖离线卷历史键 | 撤销某一功能目录权限时误删其他功能的 Bookmark | 同库写入两类 Bookmark 后撤销其一，断言另一授权引用计数不变 |
| **权限故障归因** | 穿透 `NSUnderlyingErrorKey` 拆包 POSIX 码 + 缓存命中前重开与双 `fstat` | 把 `EACCES` 误报成损坏文件，或撤权后仍读出旧缓存 | `chmod 0` 文件验证 `.accessDenied`；篡改路径验证 `.unreadableStore` |
| **单文件原子覆盖** | `.itemReplacementDirectory` 同卷暂存 + 完整性验真 + `Darwin.rename` | `NSSavePanel` 覆盖模式下写同目录 `.tmp` 遭沙盒拒绝，或写坏覆盖原图 | 真实保存面板覆盖 E2E 测试，并在失败路径验证原文件可读 |

---

* 🍎 **Mac App Store 官方下载**：如果你想体验上述只读沙盒权限收敛与安装包回执透视实践，可以在 Mac App Store 下载 [ParcelScope - 安装包检查器](https://apps.apple.com/app/id6821906122){:target="_blank" rel="noopener"}，或访问 [ParcelScope 产品主页](https://parcelscope.rbbtsn0w.me/zh/){:target="_blank" rel="noopener"} 了解离线 `.pkg` 签名与收据健康检查能力。
