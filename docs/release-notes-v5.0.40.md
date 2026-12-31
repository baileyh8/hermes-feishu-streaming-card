# HFC v5.0.40

- 本次兼容性修复让 Python 3.14 下的钩子检查忽略 CO_METHOD 与 CO_HAS_DOCSTRING 两个代码标志，以降低已观察到的卡片无法完成和重复发送纯文本回复的风险，但尚未确认报告方环境中的问题已解决。 ([#594](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/594))
- 适配 Hermes v1.0.8 官方源码，支持安装和卡片投递。安装器仍会校验源码，修改过的文件需单独核验。 ([#598](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/598))

本期贡献者

报告与诊断 [DMarshall0114](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/592#issuecomment-7804435484) ([#592](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/592)) · 代码实现 hfc-rsi-baileyh8[bot] ([#594](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/594))

各项修复的复现和验收见对应 PR。正式发行页另列本批次的安装和平台验收范围。

已验证官方 Hermes v1.0.8（`a6a705983d77be85fa50121eb5f7768f4f6c321d`）。Linux amd64 官方镜像使用配置 schema 60，安装、重装与源码还原均已验收。
