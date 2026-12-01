# v5.0.33 · Hermes v0.23.5

Supports PM installation and background reply delivery on official Hermes v0.23.5.

HFC verifies the PM configuration writer, launcher and completion callback against the official source at `a428f5344f77`. On an in-place upgrade, run setup with the existing Hermes home and configuration. Check that doctor reports full compatibility and finds `admission_completion`.

When a queued reply permits silence, HFC recognizes a standalone `~silent` or `~silent~` even if it arrives in several chunks. Ordinary text such as `~silent/notes` retains its original content. The reporter’s original event source is unknown. Thanks to mouyong for the screenshots. [#536](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/536)

Lite-G and ywarmy provided the Linux and macOS upgrade evidence in [#559](https://github.com/baileyh8/hermes-feishu-streaming-card/issues/559). Dependabot supplied the CodeQL update in [#560](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/560).

The optional `card.emoji_theme` setting defaults to `off`. Both `classic` and `lobster` add a glyph to the current action. The lobster theme also changes the header state glyph. In the Feishu desktop test group, the two candidate cards showed ⏳ and 🦞 above the same 📖 file-reading action. These were generated tool events. Android, iOS and a live Gateway/model turn were not tested. Thanks to jackwude for the implementation. [#546](https://github.com/baileyh8/hermes-feishu-streaming-card/pull/546)
