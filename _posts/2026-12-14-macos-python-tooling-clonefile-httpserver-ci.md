---
layout: post
title: "macOS CI 总是慢得莫名其妙？别全怪 xcodebuild，这几处外围脚本细节最烧时间"
date: 2026-12-14 10:30:00 +0800
categories: [Tools, Project]
tags: [macos, apfs, clonefile, ci-optimization, python, devops, apple-ci]
description: "macOS CI 耗时飙高，往往不全是 xcodebuild 编译的锅。本文拆解构建与测试脚本里最烧 Runner 时间的几处暗坑：HTTPServer 反向 DNS 阻塞、APFS 拷贝未走 clonefile，以及按字母序分片的长尾效应。"
image:
  path: /assets/img/post/macos-python-tooling-clonefile-httpserver-ci/cover.png
  alt: "macOS CI 外围脚本优化：环回 HTTP 服务加速、APFS 写时复制与均衡的 CI 分片时间线"
---

排查 macOS CI 耗时飙高时，大家的第一反应几乎都是盯紧 `xcodebuild` 编译和 `DerivedData` 缓存。可不少团队把构建缓存优化完之后，还是会发现整条流水线在“准备测试夹具、拉起本地预览、等待分片收尾”这些外围步骤上白白烧掉不少 Runner 分钟数——尤其是在按分钟计费的托管 macOS Runner 上，每一分钟外围空等都是实打实的账单（关于构建机选型与任务分流，之前在 [成本敏感型 Apple CI 架构](/posts/cost-aware-apple-ci-design/) 里也展开过）。

这背后很常见的一个原因，是仓库里那批用 Python 写的打包、校验和测试胶水脚本：**标准库的跨平台默认实现，并不知道自己正跑在 macOS 临时虚拟机和 APFS 卷上。** 下面这三处暗坑，在日常本地开发机上几乎感觉不到，一上 CI 就会被高频放大。

## 一、本地临时 `HTTPServer` 绑定 `127.0.0.1`，却在 CI 上白等半分钟

很多端到端测试、WebView 预览或者静态页截图脚本，都会在测试进程里用 Python 临时起一个 `ThreadingHTTPServer(("127.0.0.1", port), Handler)`。在本地 MacBook 上它几毫秒就绪，可搬到某些 macOS CI 节点上，每次启动服务却可能莫名其妙卡住几十秒。

翻开 CPython 标准库 `http/server.py` 里 `HTTPServer.server_bind` 的源码，一共只有五行：

```python
def server_bind(self):
    """Override server_bind to store the server name."""
    socketserver.TCPServer.server_bind(self)
    host, port = self.server_address[:2]
    self.server_name = socket.getfqdn(host)
    self.server_port = port
```

问题就出在 `socket.getfqdn(host)` 这一行。它会尝试对绑定地址做反向主机名解析；在没有本地 PTR 缓存或者 mDNS 响应受限的临时 CI 虚拟机里，`getfqdn` 会一直阻塞到系统解析超时才回退。对于只监听环回地址（`127.0.0.1`）的测试服务来说，去查 FQDN 纯属白白浪费 Runner 时长。

写个十几行的子类直接调 `socketserver.TCPServer.server_bind(self)`，顺手把端口分配和停机轮询一并收紧，这段卡顿就彻底消除了：

```python
import socketserver
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

class LoopbackHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def server_bind(self) -> None:
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = host
        self.server_port = port

server = LoopbackHTTPServer(("127.0.0.1", 0), SimpleHTTPRequestHandler)
actual_port = server.server_port
thread = threading.Thread(
    target=server.serve_forever,
    kwargs={"poll_interval": 0.01},
    daemon=True,
)
thread.start()
```

这里同时修掉了另外两个拖慢 CI 的小毛病：一是传端口 `0` 让内核原子分配空闲端口，省掉“先探测端口再绑定”的并发抢占竞态；二是把 `serve_forever` 默认 `0.5s` 的 `poll_interval` 压到 `0.01s`，上百个用例反复起停服务时能省掉大量干等 `server.shutdown()` 的空耗。

## 二、大体积测试素材与包体：`shutil` 不会走 APFS `clonefile(2)`

在 macOS 上写 Swift 时，调用 `FileManager.default.copyItem(at:to:)` 在同一块 APFS 卷上复制几百兆的 `.xcarchive`、录屏原片或测试夹具几乎是瞬间完成的——Foundation 底层会自动走 APFS 的写时复制（Copy-on-Write）克隆，新文件与原文件共享数据块，只有后续真正发生修改时才按块分离。

但换到 CI 的 Python 准备脚本里，标准库的 `shutil.copyfile` 至今不会在 macOS 上默认走 `clonefile(2)`，它会老老实实把几百兆字节从头读到尾再重新落盘一遍。如果每个测试任务都要把母本素材放进独立暂存目录做隔离加工，磁盘 I/O 和构建机等待时间都会成倍膨胀。

`clonefile(2)` 的 C 接口很干净，直接用内置 `ctypes` 调 `libSystem` 就能补上零拷贝克隆，不需要任何第三方 C 扩展：

```python
import ctypes
import errno
import os
import shutil
import stat
import sys
from pathlib import Path

# Defined in macOS SDK <sys/clonefile.h>
CLONE_NOFOLLOW = 0x0001

_FALLBACK_ERRNOS = {
    errno.EXDEV,       # Cross-device link (e.g. different mount or external volume)
    errno.ENOTSUP,     # Filesystem does not support clonefile (e.g. ExFAT / NFS)
    errno.EOPNOTSUPP,
    errno.ENOSYS,
}

def clone_or_copy(source: Path, destination: Path) -> str:
    src_stat = source.lstat()
    if stat.S_ISLNK(src_stat.st_mode) or not stat.S_ISREG(src_stat.st_mode):
        raise ValueError(f"Refusing to stage non-regular or symlinked source: {source}")
    if destination.is_symlink() or destination.exists():
        raise FileExistsError(f"Destination must not exist: {destination}")

    if sys.platform == "darwin":
        libc = ctypes.CDLL(None, use_errno=True)
        clonefile = getattr(libc, "clonefile", None)
        if clonefile is not None:
            clonefile.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32]
            clonefile.restype = ctypes.c_int
            rc = clonefile(os.fsencode(source), os.fsencode(destination), CLONE_NOFOLLOW)
            if rc == 0:
                return "clonefile"

            err = ctypes.get_errno()
            if err not in _FALLBACK_ERRNOS:
                raise OSError(err, os.strerror(err), str(source), None, str(destination))

    shutil.copyfile(source, destination)
    return "copy"
```

放进 CI 流水线时有两处边界要守住：

一是**区分“文件系统不支持”和“真出错”**。源文件和暂存目录跨了挂载卷（`EXDEV`），或跑在 ExFAT / 网络盘上（`ENOTSUP`），退回 `shutil.copyfile` 是合理降级；但遇到权限不足（`EACCES`）、I/O 故障（`EIO`）或磁盘满（`ENOSPC`），必须直接抛异常暴露出来，不要悄悄再拷一遍掩盖现场。返回值 `"clonefile"` / `"copy"` 打在 CI 日志里，也能一眼确认 Runner 上到底有没有走成零拷贝。

二是留意 `man 2 clonefile` 的两项系统限制：不建议直接对目录树调 `clonefile`（目录应交由 `copyfile(3)` 或逐文件克隆）；另外由于克隆当下不分配新数据块，即使 `clonefile` 返回成功，后续修改克隆文件时如果卷空间耗尽，写入那一刻依然可能触发 `ENOSPC`。

文件放得快，任务结束清理暂存区时更要防符号链接逃逸（本地工具的路径边界防护可参考 [高防御性本地 MCP Server 的安全沙盒实践](/posts/safe-local-mcp-server-architecture/)）。与其“遇到符号链接静默跳过”，不如在盘点阶段显式传 `followlinks=False` 搭配 `lstat()`，一旦在工作区里撞见符号链接当场报错停机：

```python
import os
import stat
from pathlib import Path

def collect_reclaimable_files(root: Path) -> list[tuple[Path, int]]:
    if root.is_symlink():
        raise ValueError(f"Refusing symlinked cache root: {root}")
    if not root.exists():
        return []

    collected: list[tuple[Path, int]] = []
    for current, dirs, names in os.walk(root, followlinks=False):
        base = Path(current)
        for d in dirs:
            if (base / d).is_symlink():
                raise ValueError(f"Symlinked directory inside workspace: {base / d}")
        for name in names:
            target = base / name
            info = target.lstat()
            if stat.S_ISLNK(info.st_mode):
                raise ValueError(f"Symlinked file inside workspace: {target}")
            if stat.S_ISREG(info.st_mode):
                collected.append((target, info.st_size))
    return collected
```

## 三、按字母序平分 CI 分片，重测试扎堆拖出长尾

即使把单步延迟都掐掉了，很多团队的 CI 依然会被“木桶效应”拖慢：纯逻辑单测几十毫秒就能跑完一个文件，而调了 `ffmpeg`、`swiftc`、`hdiutil` 的媒体处理与系统集成测试动辄几十秒。如果直接按文件名数量平均拆给 4 台并发 Runner，重测试很容易扎堆到同一个分片里，其他 3 台早早收工干等，整条流水线照样拉长。

更划算的做法是**先分层、再按耗时均衡分片**：把不依赖外部工具的快测试划进独立快车道，几十秒内先给 PR 反馈；慢测试层则根据历史 CI 耗时表，用 LPT（Longest Processing Time first，耗时最长优先）贪心装箱：

```python
from pathlib import Path

def lpt_shards(files: list[Path], shard_count: int, weights: dict[str, float]) -> list[list[Path]]:
    ordered = sorted(files, key=lambda p: (-weights.get(p.name, 1.0), p.name))
    buckets: list[list[Path]] = [[] for _ in range(shard_count)]
    loads = [0.0] * shard_count

    for path in ordered:
        lightest = min(range(shard_count), key=lambda idx: (loads[idx], len(buckets[idx]), idx))
        buckets[lightest].append(path)
        loads[lightest] += weights.get(path.name, 1.0)

    return [sorted(bucket) for bucket in buckets]
```

代码只有十几行，只要定期从 CI 日志里刷新那张 `weights` 耗时字典，几个并发分片的完工时间就能对齐得相当平整。如果脚本里还频繁调用 `git rev-parse` 检查目录是否在仓库内，顺手对临时目录做个快速短路并缓存仓库根路径，也能砍掉大量无谓的子进程启动开销。

---

回头看这三处改动——剪掉 `HTTPServer` 的反向 DNS 阻塞、用 `clonefile` 替代大文件全量拷贝、按历史耗时做 LPT 分片——每一处本身都只有几十行，却往往能把 macOS CI 账单里最冤枉的那部分“非编译等待”挤干。

你们团队现在的 Apple CI 流水线，时间主要卡在哪个环节？评论区回个字母聊聊：

- **A.** `xcodebuild` 编译、签名或 `DerivedData` 缓存命中率低
- **B.** 模拟器冷启动和 XCUITest 回归动辄十几分钟
- **C.** 外围准备脚本、资产打包和并发分片调度拖了后腿

如果你还在 macOS CI 上踩过其他奇葩的标准库或 Runner 耗时坑，也欢迎贴出来避坑。
