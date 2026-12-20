# SideStore zh-Hans 资源生成

`prepare.py` 在构建前合并翻译词典并生成：

- `Shared/zh-Hans.lproj/Localizable.strings`（2090 条）
- `Shared/zh-Hans.lproj/InfoPlist.strings`
- `SideBackup/zh-Hans.lproj/Localizable.strings`
- `AltStore/**/zh-Hans.lproj/*.storyboard`、`*.xib`（完整中文界面文件，覆盖 storyboard/xib 静态文案）
- `AltStore/Localization/litehook.*`（SwiftUI Text(String) 桥接依赖）
