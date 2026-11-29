# v5.0.32 Background task reply delivery

[中文](release-notes-v5.0.32.md)

Background tasks suppress the native reply only after confirmed card delivery. Hermes can still send the answer if the card write fails.

After an empty acknowledgement or disconnected replay, the Gateway checks the same event and request digest within the original deadline. If native delivery fails, a card that already contains the answer keeps it. Once native delivery and ledger success are confirmed by signed acknowledgement, cleanup waits for any pending write and updates the original and confirmed recovery cards individually.

When reliable receipts are missing, Hermes retains native fallback to avoid losing the answer, so recipients can see duplicates. Rejected cleanup writes can leave multiple full copies. If neither channel delivers, a complete answer may be temporarily unavailable.

The Feishu desktop observation applies only to the earlier commit `c1dd2aca`. The final fix uses pinned Hermes source, signed loopback HTTP and simulated recipients for delivery checks. Live Gateway/model execution, the Feishu API and desktop, Android and iOS clients have not been retested on the final release.

Extract the archive for your platform and enter `hermes-feishu-card-v5.0.32-<platform>` before running the installer. [Install](../README-install.md)

baileyh8 contributed the delivery fix and regression tests in [PR #557](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/557). Thank you to github-liu for reporting the duplicate replies and providing diagnostic evidence in [#556](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/556).
