# v5.0.32 后台任务最终回复投递

[English](release-notes-v5.0.32.en.md)

后台任务完成后，卡片确认写入全文才抑制原生回复。写卡失败时，Hermes 仍可发送原生答案。

收到空回执或重放断连时，Gateway 在原预算内核对同一事件和请求摘要。若原生发送失败，已流出的全文留在卡上。原生发送和账本成功经签名确认后，收尾会等待进行中的慢写完成，再分别更新已确认的原卡和恢复卡。

缺少可靠回执时，Hermes 会保留原生兜底以免漏答，收件人可能看到重复答案。原卡或恢复卡的收尾更新被拒时，可能保留多份全文。卡片和原生投递都不可达时，可能暂时看不到完整答案。

真实飞书桌面观察仅对应早期提交 `c1dd2aca`。最终修复的后台投递验证使用固定 Hermes 源码、签名 HTTP 回环和模拟收件端。最终版本的真实 Gateway/model、飞书 API 和桌面、Android、iOS 均未复测。

解压对应平台资产，进入 `hermes-feishu-card-v5.0.32-<platform>` 后运行安装器。 [Install](../README-install.md)

baileyh8 在 [PR #557](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/557) 提交投递修复与回归测试。感谢 github-liu 在 [#556](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/556) 报告后台任务重复回复并提供诊断线索。
