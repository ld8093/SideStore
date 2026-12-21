# SideStore

[English](./README.md) | 简体中文

> SideStore 是一款*无需电脑续签、由社区驱动*的替代应用商店，适用于未越狱的 iOS 设备

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://makeapullrequest.com)
[![Nightly SideStore build](https://github.com/SideStore/SideStore/actions/workflows/nightly.yml/badge.svg)](https://github.com/SideStore/SideStore/actions/workflows/nightly.yml)
[![.github/workflows/beta.yml](https://github.com/SideStore/SideStore/actions/workflows/beta.yml/badge.svg)](https://github.com/SideStore/SideStore/actions/workflows/beta.yml)
[![Discord](https://img.shields.io/discord/949183273383395328?label=Discord)](https://dis.sidestore.io)

![Alt](https://repobeats.axiom.co/api/embed/3a329ce95955690b9a9366f8d5598626a847d96c.svg "Repobeats analytics image")

SideStore 是一款 iOS 应用，只需使用你的 Apple ID，就能把应用侧载到 iOS 设备上。SideStore 会使用你的个人开发证书为应用重新签名，然后借助一款[专门设计的 VPN](https://github.com/jkcoxson/em_proxy) 让 iOS 认为应用是通过正常方式安装的。SideStore 还会定期在后台“刷新”应用，避免它们通常 7 天的开发证书有效期到期。

SideStore 的目标是提供无需连接电脑的侧载体验。它是 [AltStore](https://github.com/rileytestut/AltStore) 的社区驱动分支，已经实现了社区最期待的许多功能。

（欢迎参与贡献！🙂）

## 界面预览

<p align="center">
  <img src="docs/screenshots/browse.webp" width="280" alt="SideStore 简体中文版 - 浏览页">
  <img src="docs/screenshots/settings.webp" width="280" alt="SideStore 简体中文版 - 设置页">
</p>

## 环境要求
- Xcode 15
- iOS 14+
- Rustup（`brew install rustup`）

为什么要求 iOS 14？把目标版本定得这么新，可以让我们加快开发进度，毕竟并没有多少开发者拥有较旧的设备可供测试。另一个原因是 SwiftUI 对较新系统的支持完善得多，可以让我们转向更现代的 UI 代码库。
## 项目概览

### SideStore
SideStore 本身就是一个普通的沙盒化 iOS 应用。AltStore 应用 target 包含了 SideStore 的绝大部分功能，包括通过 SideStore 下载和更新应用的全部逻辑。SideStore 大量使用了大多数 iOS 开发者熟悉的标准 iOS 框架和技术。

### EM Proxy
[EM Proxy](https://github.com/jkcoxson/em_proxy) 为 SideStore 最具代表性的功能提供支持：无需电脑的安装体验。它利用一个带有额外权限的自定义 App Store 应用（[LocalDevVPN](https://github.com/jkcoxson/LocalDevVPN)）来为我们建立 VPN 隧道，从而无需付费开发者账号即可使用 [Jitterbug](https://github.com/osy/Jitterbug) 的回环（loopback）方案。

### Minimuxer
[Minimuxer](https://github.com/jkcoxson/minimuxer) 是一个可以在 iOS 沙盒中运行的 lockdown 多路复用器。它复刻了 macOS 上的 Apple usbmuxd 协议，用于在设备上与 LocalDevVPN 配合“发现”设备。

### Roxas
[Roxas](https://github.com/rileytestut/roxas) 是 Riley Testut 从 AltStore 时期起就在其多个 iOS 项目中使用的内部框架，用来简化各类常见的 iOS 开发任务。

我们希望最终能移除对它的依赖，因为它给项目增加了不少本不必要的 Objective-C 代码。

## 参与贡献 / 编译说明

请参阅 [CONTRIBUTING.md](./CONTRIBUTING.md)

## 许可证

本项目采用 **AGPLv3 许可证**。
