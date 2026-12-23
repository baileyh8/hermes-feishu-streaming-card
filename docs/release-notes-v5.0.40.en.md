# HFC v5.0.40

- This compatibility fix makes the Python 3.14 hook check ignore the CO_METHOD and CO_HAS_DOCSTRING code flags to address the observed risk of unfinished cards and duplicate plain-text replies, while reporter-site resolution remains unconfirmed. ([#594](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/594))
- Support the official Hermes v1.0.8 source for installation and card delivery. Modified source still requires verification. ([#598](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/598))

Contributors

Report and diagnosis [DMarshall0114](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/592#issuecomment-7804435484) ([#592](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/592)) · Implementation hfc-rsi-baileyh8[bot] ([#594](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/594))

Per-fix acceptance is recorded in the linked PRs. The public release includes the exact release checks.

Official Hermes v1.0.8 was verified at `a6a705983d77be85fa50121eb5f7768f4f6c321d`. The Linux amd64 official image passed installation, reinstall and source restoration with config schema 60.
