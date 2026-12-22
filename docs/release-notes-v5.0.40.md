# HFC v5.0.40

- 5.0.38/5.0.39:  base-hook-unavailable  on Python 3.14 —  _code_shape  compares raw  co_flags  (CO_METHOD / CO_HAS_DOCSTRING), cards never finalize and a duplica ([#594](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/594))
- 适配 Hermes v1.0.8 官方源码，支持安装和卡片投递。安装器仍会校验源码，修改过的文件需单独核验。 ([#598](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/598))

本期贡献者

hfc-rsi-baileyh8 bot

各项修复的复现和验收见对应 PR。正式发行页另列本批次的安装和平台验收范围。

已验证官方 Hermes v1.0.8（`a6a705983d77be85fa50121eb5f7768f4f6c321d`）。Linux amd64 官方镜像使用配置 schema 60，安装、重装与源码还原均已验收。
