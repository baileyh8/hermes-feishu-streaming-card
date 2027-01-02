"""Hermes directory plugin. The shipping V5 entry point is never imported."""
from functools import partial


def register(ctx):
    from gateway.platform_registry import platform_registry
    from hermes_cli.config import load_config_readonly

    from .upstream.register import (
        core_ships_feishu,
        platform_kwargs,
        register_doc_tools,
        register_drive_tools,
    )

    settings = load_config_readonly()
    config = settings.get("plugins", {})
    disabled = config.get("disabled", [])
    enabled = config.get("enabled", [])
    siblings = {"feishu", "hermes-feishu-card"}
    if (not isinstance(disabled, list) or not siblings.issubset(disabled)
            or not isinstance(enabled, list) or siblings.intersection(enabled)):
        raise RuntimeError("HFC6: disable the official and V5 entries before switching")
    if core_ships_feishu() or any(platform_registry.snapshot_registration("feishu")):
        raise RuntimeError("HFC6: feishu already has a provider")

    from .adapter import HfcAdapter
    from .capabilities import check_host
    from .upstream.adapter import FeishuAdapter
    from .observations import register as observe

    # Bind appearance to the registered profile, never a process-global flag.
    layout = ctx.get_config("card.layout")
    factory = (partial(HfcAdapter, single_line=True, mist=layout == "mist")
               if layout in ("single_line", "mist") else HfcAdapter)
    options = {k: ctx.get_config(k, {}) for k in ("card", "bindings", "profiles", "bots", "cron")}
    if any(options.values()):
        factory = partial(HfcAdapter, settings=options, single_line=layout in ("single_line", "mist"),
                          mist=layout == "mist")
    fields = platform_kwargs()
    fields["adapter_factory"] = factory
    # Keep stock standalone sends; reconcile only a previously attempted native Cron card.
    from .cron_delivery import standalone_sender
    fields["standalone_sender_fn"] = standalone_sender(fields["standalone_sender_fn"])
    # The official text_direct lane drops the optional job/session facts.
    # Both text and media already use this registered standalone sender.
    # Select the host's metadata-preserving standalone lane for both; it
    # still delegates ordinary sends to the same unmodified stock function.
    policy = fields.get("standalone_send")
    if policy is not None and getattr(policy, "text_direct", False):
        from dataclasses import replace
        fields["standalone_send"] = replace(policy, text_direct=False, all_sends=True)
    check_host(ctx, fields, FeishuAdapter)
    ctx.register_platform(**fields)
    entry = platform_registry.get("feishu")
    if entry is None or entry.adapter_factory is not factory:
        raise RuntimeError("HFC6: platform registration was not retained")
    register_doc_tools(ctx)
    register_drive_tools(ctx)
    observe(ctx, settings)
    from .management import register as diagnostics
    diagnostics(ctx, platform_registry, factory, options)
