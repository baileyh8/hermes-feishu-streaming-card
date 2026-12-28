"""Pinned 0.22.6 producer lifecycle provenance, never a lifecycle implementation."""
from __future__ import annotations

import ast
from collections import OrderedDict
from contextlib import asynccontextmanager, contextmanager
import builtins
from hashlib import sha256
import sys
import inspect
from pathlib import Path
import stat
import threading
from types import CodeType, ModuleType
from typing import Any, cast

from .install.patcher import RENDER_CONTRACT_VERSION as _HFC_VERSION

SOURCE_HASHES = {
    "gateway.platforms.base": "ad064118a29bbe6d0d33424fbcde01484305a501aef4aa2584f5808c9b399a3d",
    "gateway.session_ingress": "12466f9c31f57877c6ae8ea6189d76123a278bdc99e5242c13c5c4ecff0f8ae9",
    "gateway.session_authority": "207708e4aeb0bf2d8e577f145110a414d80c12da1c4e69570f0402f7d7f6d1a6",
    "gateway.session_producer_lifecycle": "8c95c5c96bc0634c22cd698068194155dc932125a6cbefaea0039a1dfb8653a8",
    "gateway.platforms.base_post_delivery": "89471cd5ff6daf8001cab6d95321b1284a81b5db4943ca3e866fe21361d79206",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
}
CORE_HASHES = {name: SOURCE_HASHES[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v0.22.7 (b200f5bc60e31588ba2cb60e288029c4a54ba5fa) keeps the ingress and
# post-delivery sources unchanged but changes authority, producer lifecycle
# and Base. The admission extraction seam itself is byte-identical. Keep a
# separate whole-file cohort so an unknown upstream cannot be accepted by a
# relaxed per-file allowlist.
SOURCE_HASHES_0227 = {
    "gateway.platforms.base": "25bce7af7473b6eb1289dc6e83570062d04fe4338620832889a28d9f598f6229",
    "gateway.session_ingress": "12466f9c31f57877c6ae8ea6189d76123a278bdc99e5242c13c5c4ecff0f8ae9",
    "gateway.session_authority": "739d26a99bb786f0f2fc84f36b5d7fa92ca01b20692100429d845164d4b76379",
    "gateway.session_producer_lifecycle": "e948b9cb02aac2e169abee70c6b2ffc04dc0edeeb22f4b3b9748ee9890ee56e3",
    "gateway.platforms.base_post_delivery": "89471cd5ff6daf8001cab6d95321b1284a81b5db4943ca3e866fe21361d79206",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
}
CORE_HASHES_0227 = {name: SOURCE_HASHES_0227[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v0.23.0 (2bd378ed1b8d6bf2192cb26e0a55ff3091e6bd19) moves settlement and
# delivery from SessionAuthority._drain into settle_and_deliver, tracked by
# session_runtime_workers.track_mutation and awaited through asyncio.shield.
# The exact source cohort therefore includes the producer, settlement, worker,
# bot-loop and delivery dependencies that those loaded bindings resolve.
SOURCE_HASHES_0230 = {
    "gateway.platforms.base": "8f73b0de236491c147f0d90d1ee7569df9f463809315c9df024412380d419c35",
    "gateway.platforms.event": "3030bcc12551de4fa1ac1a8ebb5e82426556a8ea2171341e29cab51305cf24c4",
    "gateway.session_ingress": "12466f9c31f57877c6ae8ea6189d76123a278bdc99e5242c13c5c4ecff0f8ae9",
    "gateway.session_authority": "7902f0cdca329c229a41328bec2c84103d3c5adc01bea7020b7bc76e4b26404d",
    "gateway.session_producer_lifecycle": "e948b9cb02aac2e169abee70c6b2ffc04dc0edeeb22f4b3b9748ee9890ee56e3",
    "gateway.platforms.base_post_delivery": "89471cd5ff6daf8001cab6d95321b1284a81b5db4943ca3e866fe21361d79206",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
    "gateway.session_settlement_recovery": "f33174eafa49c4ec5fe7dcf18fa70c8ed9fb8e232de86a1fb3ae66c36f1bf312",
    "gateway.session_runtime_workers": "dd10aadcce77376a04ddb03ff1587b61c9cc0910ccb04cd0e25bbaa89f32e1b4",
    "gateway.session_results": "0c00cb67eba6322b34c801604c29bab360832dfded5c15b3c0d69bc592145bb2",
    "gateway.session_queued_controls": "0c4e6a7054a891c5a625d4ce4940c2257555d75ac217ab8db6ce2302052ef903",
    "gateway.session_ingress_media": "860e3cf09dcbc7732430778037d0ad6ad68ec0ca6eabb88f1b67f483f08653e2",
    "gateway.session_retirement": "84eab1445ae3d0bd24c45325ea44f141434aa5e8d951c3ed7a6b870a7c948658",
    "gateway.session_contract": "624f45de8dcf2537266614ac14eaf98150ad6ed82ac3167f30f6f463733e7a41",
    "gateway.bot_loop_guard": "bef2b671488f0b6a26713647ae832026d2fae4fdb4d689e2968839e3fb15e621",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "bb8af52a222ee560beacdaccde18b24d4b2bba75793d527be7c9081633b5d94a",
    "gateway.run_turn_persistence": "93500872620e0dbc3eeed5f58206907cf689c7bf5315c940e3c2b120f828d6b6",
    "gateway.run_turn": "851dea07d3177ca1a274a5b94e6d490a3b22aee46f5fb57d27fb8a363a03879a",
    "hermes_state_runtime": "6bbcc688799d3ea784545b5227d20e07f8b5ce8f26fcf545825bc8a60462ee3f",
    "gateway.run": "f2eabc2972822df232375a4e32b22e79daafcec9bc2f66a6cfb305c255cf11d3",
    "gateway.run_background": "7702a2b46dd13acfe82c2bbc0fecff63761498ba0ca257fcddcf21cea0288f54",
    "gateway.run_turn_prepare": "71512a46ac5f361eb75ff3c455ada7f8486e2f28a12fec30fe8e8f7f90f44461",
    "gateway.run_turn_hygiene": "ce9d47df93e786da4547b2bf019e608bf553f893c877a6d2d22c72a05da4cf64",
    "gateway.run_turn_runner": "c20474c99ae171882f5524646b60cf5d877e596b6f753051134ce1b8840edbb6",
    "gateway.run_inbound": "2336674a0167ec46f56a0fe1f71965507ba996eddaf55eb99bbf8e11a958c645",
    "gateway.run_busy": "becd774be4e06133ef773a32cd60f5503db05cd7259b69002427d5c781f6d709",
    "gateway.run_startup": "ab836c1a752b84b008c3826d32304ec4537839900e0b7cd2a76eee34b970e70e",
    "gateway.run_notifications": "09566558ee1f967c90f62871c992db2e5922c062bdb534167e55257bdf65b003",
    "cron.scheduler": "b5956a54f05a8d360b9652149cae0f603e92bc52bb4a5af2b911fbd457f98470",
    "cron.scheduler_delivery": "a47babe7b6e1be929a5af3c8699f490f4f957c8391c62878666a8d516dbd85e2",
}
# Exact rendered bytes published with HFC 5.0.20 / bed049. Kept as a
# whole-file set so an already installed v0.23.0 Gateway remains provable
# after the SCOPED_USAGE hook changes the current rendered bytes.
LEGACY_EXPECTED_RENDERED_HASHES_0230 = {
    "cron/scheduler.py": "b5956a54f05a8d360b9652149cae0f603e92bc52bb4a5af2b911fbd457f98470",
    "cron/scheduler_delivery.py": "09ed28e78e0230c87070c3159f669155a13050405e162d9817a312196c0ad4ce",
    "gateway/platforms/base.py": "fbec459568bc66d231514ea172fe10f127a5861197043760769d2cf9552cb9e3",
    "gateway/run.py": "f2eabc2972822df232375a4e32b22e79daafcec9bc2f66a6cfb305c255cf11d3",
    "gateway/run_background.py": "7702a2b46dd13acfe82c2bbc0fecff63761498ba0ca257fcddcf21cea0288f54",
    "gateway/run_busy.py": "a5ea46067ed52619821a8e84101cc2ab49d44085abcd40556819e2d61b8dcc29",
    "gateway/run_inbound.py": "974d23c4a4dc4dc07e532b06b75a130ac8edbf56a6a2239a0754ad591051c93f",
    "gateway/run_notifications.py": "e156bced1c28743477f6c405aa833f40b9ef5836ac258a7b1705ec6b7a056c71",
    "gateway/run_startup.py": "68f549a53eebfd578002b748e6454a21229a312495bc5405cae0a633eb88c17d",
    "gateway/run_turn.py": "167dde1ba8a25837919bd54c23cc99982a182e2324244345962999ee706eaeda",
    "gateway/run_turn_hygiene.py": "ce9d47df93e786da4547b2bf019e608bf553f893c877a6d2d22c72a05da4cf64",
    "gateway/run_turn_persistence.py": "060d37dd63e4577ac6835bb51ebdbe688566460f872294f59185afd42021d553",
    "gateway/run_turn_prepare.py": "71512a46ac5f361eb75ff3c455ada7f8486e2f28a12fec30fe8e8f7f90f44461",
    "gateway/run_turn_runner.py": "b5738f97091e43b4b4d05fb005498854d471373d65afb864f7378057eab03914",
}
CORE_HASHES_0230 = {name: SOURCE_HASHES_0230[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v0.23.1 (3b42157858) drifts 17 of the 31 closure files while the admission
# functions, the Base extraction seam and the settlement/delivery topology
# stay byte-compatible (issue #520). The whole-file set pins the exact stable
# tag bytes; unknown main builds still fail the whole-file cohort check.
SOURCE_HASHES_0231 = {
    "gateway.platforms.base": "8f5813ace60349909b00ade69fc04015059f4a6d8f12db12906de99468339919",
    "gateway.platforms.event": "7ddf46f25469700c8d63f00e47cffa5a04efffa2230612fa7295e6e48265550f",
    "gateway.session_ingress": "a7d7b2b575a85248da4a9a465779b6069293fd88aeaec3a2ceccd9a016013993",
    "gateway.session_authority": "ec45262a22582fe3a94f99f9b7d73f94a251c52e792dbf9992710baa419fe2c3",
    "gateway.session_producer_lifecycle": "e948b9cb02aac2e169abee70c6b2ffc04dc0edeeb22f4b3b9748ee9890ee56e3",
    "gateway.platforms.base_post_delivery": "89471cd5ff6daf8001cab6d95321b1284a81b5db4943ca3e866fe21361d79206",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
    "gateway.session_settlement_recovery": "f33174eafa49c4ec5fe7dcf18fa70c8ed9fb8e232de86a1fb3ae66c36f1bf312",
    "gateway.session_runtime_workers": "1a77ffe9685daab40b0a04a1d48b1cee664c079bec90bfca4ea446bb29bb4267",
    "gateway.session_results": "0c00cb67eba6322b34c801604c29bab360832dfded5c15b3c0d69bc592145bb2",
    "gateway.session_queued_controls": "0c4e6a7054a891c5a625d4ce4940c2257555d75ac217ab8db6ce2302052ef903",
    "gateway.session_ingress_media": "860e3cf09dcbc7732430778037d0ad6ad68ec0ca6eabb88f1b67f483f08653e2",
    "gateway.session_retirement": "84eab1445ae3d0bd24c45325ea44f141434aa5e8d951c3ed7a6b870a7c948658",
    "gateway.session_contract": "624f45de8dcf2537266614ac14eaf98150ad6ed82ac3167f30f6f463733e7a41",
    "gateway.bot_loop_guard": "bef2b671488f0b6a26713647ae832026d2fae4fdb4d689e2968839e3fb15e621",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "221fc6c0aea9241492481127f766e424ef2f36d278dfe57fbdd7ab13bfd42c43",
    "gateway.run_turn_persistence": "421a6e53664e91fcd7850908651a8ffdeef9d8b9b16a5883650a907459a94bfa",
    "gateway.run_turn": "32de792e49dbe085fca9ce17cf75e522a7ef67dcc375bd465e274127f089e333",
    "hermes_state_runtime": "6bbcc688799d3ea784545b5227d20e07f8b5ce8f26fcf545825bc8a60462ee3f",
    "gateway.run": "680c3c2cea322293f10ed52dd5a98546128a971623bad2d03c0e53052c649fb2",
    "gateway.run_background": "18fdb6a7fe408361544eca51d15659ec868d02876abce6866bc139bc454ff27f",
    "gateway.run_turn_prepare": "63fdc7cbdf694e7b7a22b309dd99f131b23adf0e606e107c608d895b2a24edda",
    "gateway.run_turn_hygiene": "ce9d47df93e786da4547b2bf019e608bf553f893c877a6d2d22c72a05da4cf64",
    "gateway.run_turn_runner": "76a97f48cc5f769c84991644957e0e9d64c4be60dbd0774ec7457e740da253fb",
    "gateway.run_inbound": "8113f9fc356f18c6eeaf985e1e523a09826933dea2b81ed227461b9f559dae39",
    "gateway.run_busy": "0cda08c818b0b23bd6cf784073688fbf5ee05015d95feb5ecd8c90775a0c7f2e",
    "gateway.run_startup": "51e47a16005c7ae68f190499c5998e3fffeb1c4df07a9ccdee2bec1012fd6884",
    "gateway.run_notifications": "09566558ee1f967c90f62871c992db2e5922c062bdb534167e55257bdf65b003",
    "cron.scheduler": "f9ceb83475ba1e7518f43ef99116662b28acb3b39316d18908c0c5dc4fd43e97",
    "cron.scheduler_delivery": "ee4010c0b19e8fe71e22dc8cb82fddb70653e8583833066768199bba3de80573",
}
CORE_HASHES_0231 = {name: SOURCE_HASHES_0231[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v0.23.2 (ae2a81ccc0) extracts the delivery ledger, binds admitted turns
# through agent.runtime_scope, and keeps the settlement topology otherwise
# registered through the same 0.23 function names. The whole-file set pins
# this exact stable tag, including the two new binding peers.
SOURCE_HASHES_0232 = {
    "gateway.platforms.base": "9820518ed01e88737dd07bc0927ed63d949a41bbbc851f012af5e79159c29bec",
    "gateway.platforms.event": "9cd0bb259089d41d4aa8e7f04ce84bfbb0bd1cbd1639f862281c9901ea8b0780",
    "gateway.session_ingress": "b3ca8a13d8cfd80e3d27a0479497aad5ec7306d96fde459759057a1effdb5837",
    "gateway.session_authority": "7707c8973647ea5bb223b3c0e44f6d7bf21d121a850a3ca194f4575c6dc2625d",
    "gateway.session_producer_lifecycle": "10ac034ab08317b336afa8a479b3a6c49171db831a807c4833180695cace3dbe",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
    "gateway.session_settlement_recovery": "f33174eafa49c4ec5fe7dcf18fa70c8ed9fb8e232de86a1fb3ae66c36f1bf312",
    "gateway.session_runtime_workers": "56a1358b17328809ebac7b1775d671a03f8938bb0290812b14acd2fa3b03f538",
    "gateway.session_results": "0c00cb67eba6322b34c801604c29bab360832dfded5c15b3c0d69bc592145bb2",
    "gateway.session_queued_controls": "0c4e6a7054a891c5a625d4ce4940c2257555d75ac217ab8db6ce2302052ef903",
    "gateway.session_ingress_media": "59c640295e383e4fe03338546926dd6f959301d0601415b88270dc06ef87e7e2",
    "gateway.session_retirement": "84eab1445ae3d0bd24c45325ea44f141434aa5e8d951c3ed7a6b870a7c948658",
    "gateway.session_contract": "624f45de8dcf2537266614ac14eaf98150ad6ed82ac3167f30f6f463733e7a41",
    "gateway.bot_loop_guard": "bef2b671488f0b6a26713647ae832026d2fae4fdb4d689e2968839e3fb15e621",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "1e994d925ad1b3315cee5825dbc0b40a2aa525f514a9dc1a05d6a07c6e4c1fd5",
    "gateway.run_turn_persistence": "123d81d424a3ea9de8518f9fc3d71d6c52c8f5b89d057ee8646509dc8d651d0d",
    "gateway.run_turn": "834c924b1b5b83816ba228800f4b2daff39d10e9ef046ba32f28f2133752284b",
    "hermes_state_runtime": "52a0bd8e4ff76cbfa2d281876f4778b37ae9789e50f5e64fe57c253c8aec3088",
    "gateway.run": "286925a9fb47f11c805eb0a7df67343821fb3305fda1ecea42bbad265e5e4c31",
    "gateway.run_background": "728fa3f938460e0f8eb984e7cf669dc9c09c794523e53d52c9e63f07c8ca26ad",
    "gateway.run_turn_prepare": "df1799aca1a0a094ec91bc0a74a9dc0136f3a5a90cb5ef75b780ef56e772cd67",
    "gateway.run_turn_hygiene": "ce9d47df93e786da4547b2bf019e608bf553f893c877a6d2d22c72a05da4cf64",
    "gateway.run_turn_runner": "c7d0ffc2bc87d128a854b29844397006bf1fef990454fae7c325de22c9e4b1b6",
    "gateway.run_inbound": "fde93a81800cf6fac7adb4b090e3ce26ec6468bcbb86dade0c5704d6b0bdc50a",
    "gateway.run_busy": "9f9f20bd5cc3a3b7e12b36d3fe74a5e2f3d1bc13e5ec93ad7e5c120e79996645",
    "gateway.run_startup": "46814a6c1de58ecb77771fd262d73df80fa98f6c014a680634c4df9bcbdc75e7",
    "gateway.run_notifications": "f0ffbda6d6470d2b527dfcfb18f6a1ccf8db4f35472fe2659667dee8dd1455c3",
    "cron.scheduler": "16a04e47b6a117f1f6693e7eb74eb1cfbdc400902614572f74bc5e974144262b",
    "cron.scheduler_delivery": "592b39785a54edbb9cc41d9076c2b77777bacadb568a47a40f0b0c92fb0d6a7f",
    "agent.runtime_scope": "688fc3336f97e688976084af3d601186a3bc0a97b0951d475a2cb7c37f4baa53",
    "gateway.platforms.base_delivery_ledger": "8c8aefe86a6ec3bc05f77136f26bfb2b3d6f82cf7d533777e9ea5da26e6bdee0",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
}
CORE_HASHES_0232 = {name: SOURCE_HASHES_0232[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v0.23.3 (caafe5389ae5) replaces hermes_state_runtime and authority.db with
# the persistence_assembly.Persistence handle and repository interfaces.
SOURCE_HASHES_0233 = {
    "gateway.platforms.base": "9820518ed01e88737dd07bc0927ed63d949a41bbbc851f012af5e79159c29bec",
    "gateway.platforms.event": "9cd0bb259089d41d4aa8e7f04ce84bfbb0bd1cbd1639f862281c9901ea8b0780",
    "gateway.session_ingress": "060e9b3a65c876f1a3d4a10c3d2e4fea9251348611530bf60eebec1174ffa732",
    "gateway.session_authority": "0c63dfc2b7bde9a8392373cc91a67518d8e91956be96f9b01c31f3bc514678c4",
    "gateway.session_producer_lifecycle": "10ac034ab08317b336afa8a479b3a6c49171db831a807c4833180695cace3dbe",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
    "gateway.session_settlement_recovery": "4871ef45afb1e2815519fde1f6f31ed6d584c8f7121800f1d07f361a28598baf",
    "gateway.session_runtime_workers": "56a1358b17328809ebac7b1775d671a03f8938bb0290812b14acd2fa3b03f538",
    "gateway.session_results": "577b7dad0ccecfd1fd004e9589d5b6c901724bae0df8cc84a8e2d2a58b0679bc",
    "gateway.session_queued_controls": "0fcc42c3ca31b054c5d500d8c55139714673d44712e5c4d063ef6d8761b36323",
    "gateway.session_ingress_media": "3a47222d2fe85e3480c716c3aa0a664855b5b15eeb41db26fd441dfd8f49f13a",
    "gateway.session_retirement": "225bcb76236e8c1661683bc9d7061414cf8461a61741235208ee17259c7b1584",
    "gateway.session_contract": "624f45de8dcf2537266614ac14eaf98150ad6ed82ac3167f30f6f463733e7a41",
    "gateway.bot_loop_guard": "bef2b671488f0b6a26713647ae832026d2fae4fdb4d689e2968839e3fb15e621",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "1e994d925ad1b3315cee5825dbc0b40a2aa525f514a9dc1a05d6a07c6e4c1fd5",
    "gateway.run_turn_persistence": "388ed2200bfc5bc983585e28e3755c4e14daa57ed55b79b5d6afc15fe7ed3f30",
    "gateway.run_turn": "834c924b1b5b83816ba228800f4b2daff39d10e9ef046ba32f28f2133752284b",
    "gateway.run": "6e8585f22f61d2c70a43bade1c212448ae9388d6a68c47a3a307dbe3833d1d97",
    "gateway.run_background": "57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d",
    "gateway.run_turn_prepare": "5ff3ab81b38d019b8568126dcfb24424db0553c377fdbaeff9b19ce8b42f4848",
    "gateway.run_turn_hygiene": "b5e59f36c1cefa1aacf19ff272e0603aadac200417e4cf84365559145a1204c4",
    "gateway.run_turn_runner": "3843440af2cd02c925e6adebd093090d35dbec5df79d8bb627d4f60960da2c97",
    "gateway.run_inbound": "f46b4b79c0b3bb175c3a6a3e0738e69e17cc7a81ead4f51c43d7a1a903f1ebf1",
    "gateway.run_busy": "97400a866f83aea698ff4612ca78db6bc615a6de0bc6b86a41559aa10c1a6343",
    "gateway.run_startup": "46814a6c1de58ecb77771fd262d73df80fa98f6c014a680634c4df9bcbdc75e7",
    "gateway.run_notifications": "75de0c0166333fb452e5c6e2ad833c9115c1989f5fc1a6194e1bdf8479ed7dee",
    "cron.scheduler": "3e62309da97546e4edf5cd5dcfe20af887a6467da3f7d6bf7f6ea1cc1678d96a",
    "cron.scheduler_delivery": "592b39785a54edbb9cc41d9076c2b77777bacadb568a47a40f0b0c92fb0d6a7f",
    "agent.runtime_scope": "688fc3336f97e688976084af3d601186a3bc0a97b0951d475a2cb7c37f4baa53",
    "gateway.platforms.base_delivery_ledger": "8c8aefe86a6ec3bc05f77136f26bfb2b3d6f82cf7d533777e9ea5da26e6bdee0",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
    "gateway.session_persistence": "e2430093c68fa427f59f592ac43dd98f3a5f2da3e87cf20b88f4bc5b39da9eda",
    "persistence_assembly": "c8e2502953355e25f0aa8b51da02d609c60f436e8aefd204f2b343849fc7d1c1",
    "persistence.core.context": "45b4c51124f4af2482cf36aa24e432b4de07dc4e10480ea71f187206a450d183",
    "persistence.authority.admissions": "1ce1a98a606366b8a55730ba7d063b0b5fe7c61620570333d983236495fed69b",
    "persistence.authority.runtime": "ea46178b036e374e8f331a3272b3bb99392cad259a881d35bc4d0f9b9b8d22f3",
    "persistence.sqlite._backend": "cfd0dcad6a30703992f73f8e783fdf618f5d5df22c1ec777a2e651176fcebfb1",
    "persistence.sqlite.authority.admissions": "155a22668ec297299dd1e5e1d36b59af6b644f23e4ae6213e2397b3c5477e27f",
    "persistence.sqlite.authority.runtime": "a1e12f7bcecc9bcba07f06f1117fc3a9ce1c60a90ee3df31f56db48ea35df120",
    "persistence.sqlite.authority._admission_store": "a8909f05d61204780fe39c5cc12471f2779064c379aab3a8037e82df02430f17",
    "persistence.sqlite.authority._runtime": "47a110248a9b797162ba2aa09993746fa729e3b53f26afbd48d1983aa1bf9df0",
    "persistence.sqlite.authority._runtime_ends": "04bceb83966e762cf99e07dcd58bfff6742855d944ee1407457aa62e65ee5324",
}
CORE_HASHES_0233 = {name: SOURCE_HASHES_0233[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v0.23.4 (8fc037444731) keeps the v0.23.3 Persistence handle and SQLite
# repository layout while adding retry_input in persistence.authority.vocabulary.
SOURCE_HASHES_0234 = {
    "gateway.platforms.base": "9820518ed01e88737dd07bc0927ed63d949a41bbbc851f012af5e79159c29bec",
    "gateway.platforms.event": "9cd0bb259089d41d4aa8e7f04ce84bfbb0bd1cbd1639f862281c9901ea8b0780",
    "gateway.session_ingress": "060e9b3a65c876f1a3d4a10c3d2e4fea9251348611530bf60eebec1174ffa732",
    "gateway.session_authority": "0145e0d877c80a29df8b9b6161f14dce8e04ee92b2ef5f93f5ef7c26042af840",
    "gateway.session_producer_lifecycle": "10ac034ab08317b336afa8a479b3a6c49171db831a807c4833180695cace3dbe",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
    "gateway.session_settlement_recovery": "4871ef45afb1e2815519fde1f6f31ed6d584c8f7121800f1d07f361a28598baf",
    "gateway.session_runtime_workers": "56a1358b17328809ebac7b1775d671a03f8938bb0290812b14acd2fa3b03f538",
    "gateway.session_results": "577b7dad0ccecfd1fd004e9589d5b6c901724bae0df8cc84a8e2d2a58b0679bc",
    "gateway.session_queued_controls": "0fcc42c3ca31b054c5d500d8c55139714673d44712e5c4d063ef6d8761b36323",
    "gateway.session_ingress_media": "3a47222d2fe85e3480c716c3aa0a664855b5b15eeb41db26fd441dfd8f49f13a",
    "gateway.session_retirement": "225bcb76236e8c1661683bc9d7061414cf8461a61741235208ee17259c7b1584",
    "gateway.session_contract": "624f45de8dcf2537266614ac14eaf98150ad6ed82ac3167f30f6f463733e7a41",
    "gateway.bot_loop_guard": "bef2b671488f0b6a26713647ae832026d2fae4fdb4d689e2968839e3fb15e621",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "1e994d925ad1b3315cee5825dbc0b40a2aa525f514a9dc1a05d6a07c6e4c1fd5",
    "gateway.run_turn_persistence": "388ed2200bfc5bc983585e28e3755c4e14daa57ed55b79b5d6afc15fe7ed3f30",
    "gateway.run_turn": "834c924b1b5b83816ba228800f4b2daff39d10e9ef046ba32f28f2133752284b",
    "gateway.run": "cadcb61e751d3f6f9bd5fca4a8260ff087982db6d6f6230534d77959ab55e294",
    "gateway.run_background": "57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d",
    "gateway.run_turn_prepare": "5ff3ab81b38d019b8568126dcfb24424db0553c377fdbaeff9b19ce8b42f4848",
    "gateway.run_turn_hygiene": "b5e59f36c1cefa1aacf19ff272e0603aadac200417e4cf84365559145a1204c4",
    "gateway.run_turn_runner": "3843440af2cd02c925e6adebd093090d35dbec5df79d8bb627d4f60960da2c97",
    "gateway.run_inbound": "f46b4b79c0b3bb175c3a6a3e0738e69e17cc7a81ead4f51c43d7a1a903f1ebf1",
    "gateway.run_busy": "97400a866f83aea698ff4612ca78db6bc615a6de0bc6b86a41559aa10c1a6343",
    "gateway.run_startup": "cc6a201423360a62b8c371b9cbaeb13782c9d05beb5e5dfd4252c52ff136d72f",
    "gateway.run_notifications": "75de0c0166333fb452e5c6e2ad833c9115c1989f5fc1a6194e1bdf8479ed7dee",
    "cron.scheduler": "111bb5768c9bf576d938535136eb37fd1f9074b37fea02e36a0b2c066380d285",
    "cron.scheduler_delivery": "592b39785a54edbb9cc41d9076c2b77777bacadb568a47a40f0b0c92fb0d6a7f",
    "agent.runtime_scope": "688fc3336f97e688976084af3d601186a3bc0a97b0951d475a2cb7c37f4baa53",
    "gateway.platforms.base_delivery_ledger": "8c8aefe86a6ec3bc05f77136f26bfb2b3d6f82cf7d533777e9ea5da26e6bdee0",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
    "gateway.session_persistence": "e2430093c68fa427f59f592ac43dd98f3a5f2da3e87cf20b88f4bc5b39da9eda",
    "persistence_assembly": "c8e2502953355e25f0aa8b51da02d609c60f436e8aefd204f2b343849fc7d1c1",
    "persistence.core.context": "45b4c51124f4af2482cf36aa24e432b4de07dc4e10480ea71f187206a450d183",
    "persistence.authority.admissions": "94e4045734c0e76a8c6b13db8037e9ae1e657b92ae0128d4f67d6fc57284d0c1",
    "persistence.authority.runtime": "ea46178b036e374e8f331a3272b3bb99392cad259a881d35bc4d0f9b9b8d22f3",
    "persistence.sqlite._backend": "cfd0dcad6a30703992f73f8e783fdf618f5d5df22c1ec777a2e651176fcebfb1",
    "persistence.sqlite.authority.admissions": "155a22668ec297299dd1e5e1d36b59af6b644f23e4ae6213e2397b3c5477e27f",
    "persistence.sqlite.authority.runtime": "a1e12f7bcecc9bcba07f06f1117fc3a9ce1c60a90ee3df31f56db48ea35df120",
    "persistence.sqlite.authority._admission_store": "80110082dd4fcb6daf1424dc1959330f8199424d7529c7964f1a4fa778e577d0",
    "persistence.sqlite.authority._runtime": "c2399dc8cde5ea670415971d7b9bebd8a149dc2634f262357e4c62e78179d547",
    "persistence.sqlite.authority._runtime_ends": "04bceb83966e762cf99e07dcd58bfff6742855d944ee1407457aa62e65ee5324",
    "persistence.authority.vocabulary": "d744840c65b955cb117182a5abbc57bbe8e6211dd75aae40aadf27ad07fea328",
}
CORE_HASHES_0234 = {name: SOURCE_HASHES_0234[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v0.23.5 (a428f5344f77) retains the Persistence owner. Bind the updated
# automation admission and envelope restore alongside its exact Gateway cohort.
SOURCE_HASHES_0235 = {
    **SOURCE_HASHES_0234,
    "cron.scheduler": "3b62bb315efa2f9adb7f860aa16a2de097f0cb7464aee05ab14457082a9676e3",
    "cron.scheduler_delivery": "126be419cbd932a161a4549526481ffec6d5798f887f1ac858160377b2447675",
    "gateway.platforms.event": "bb450a478765e37bcea9837ae35ee29264fd7021dd5c6772b0e5b4caca943e49",
    "gateway.run": "34af97f5f89e8d2ff5a8e70e41764378785b6a4063283582f1355d5efaa0b670",
    "gateway.run_busy": "dab637f285ff72e78f3663d6c35a3e2e8c929ebc2478d5ebaf57e47e31344cd0",
    "gateway.run_notifications": "a210ce735a06ddadc599baae663d8cbb410c561a279784f645816a77691dc5ba",
    "gateway.run_startup": "66cbea02877fe6d60a0a842fae365dcf7da36fdda9968a4ec63a65f33fc43fa2",
    "gateway.run_turn": "aab16b3e3930d7a694a8af3b6ffc3bfb5fe176b809d38a8ed956d6026073d18a",
    "gateway.session_authority": "f9e1a6f22101f87f33befe7429f974059074185aa5b8d4df7d02dc13b08a0934",
    "gateway.session_automation": "6dc4d8ec4dca00fbca32f9ee53f88e0fb52b9729e258a7d901f2c99e01f3ac0f",
    "gateway.session_envelope": "8f3e2aa4e3303cbcc40d20d6709f1d7a175c7b6c8c4104db9758de07e469b41c",
    "gateway.session_persistence": "f83a211b909f33e7265dc934471a11937236c925e857be9240f40036c56812a9",
}
CORE_HASHES_0235 = {name: SOURCE_HASHES_0235[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v0.23.6 (a6d60eda2aa6) keeps the same admission, Persistence and terminal
# ownership topology. Bind its exact Gateway/Persistence cohort so display
# state and producer replay remain source-verified rather than version-guessed.
SOURCE_HASHES_0236 = {
    **SOURCE_HASHES_0235,
    "gateway.platforms.base": "e322d7b76f65973b2a7353474221a33a25661569f47fc6a715c8202f8e99f83b",
    "gateway.platforms.event": "500592caa6b82244b32ceb8e844d4634a5d8835e3afc3e96e5830901e5cec52e",
    "gateway.session_authority": "237de92d240c33a8e509b4c49f79106a29ccf53fb30d84376fbba8f89172e880",
    "gateway.session_runtime_workers": "f51a46686f5cc9305b65b3a62cbb6172a3fc326d1a7255cf63d3510b75cf28e2",
    "gateway.session_results": "33d3987ad93c0ed7c71be37d91cb9a9edd1393324048c392b76b4a6c9db04a5e",
    "gateway.session_contract": "4316aa22747ef1edbe101eb27db561a226fa2b36a3dc7a7a4694342a481828b9",
    "gateway.bot_loop_guard": "356fd5a990500fe8f409becaeb95e3152be952fddf9c533949ab57d3307bdc49",
    "gateway.authz_mixin": "33293fb048bf3e93943bb4cbcfa7150c9c85dd86d6f4dc27ea189e6b40d7c685",
    "gateway.run_turn_persistence": "f00433aa301bcbd339caddaac41fdf38b2f425dab42625283f1617e235f75a11",
    "gateway.run_turn": "c5c526b64e4b6049dd875834cb48d18aa33c0ebb8bfc2fcb6043c338e6b63c19",
    "gateway.run": "3362a6e3ed4f659d823503ef18ef14ed8b2f05dc4ce71f5eac06404fccdcc2a3",
    "gateway.run_turn_prepare": "fe52a4501a4f0e350fba3ee6cdea920c4a9fc8d9ae85433e7b6a42bbd28b8b73",
    "gateway.run_turn_hygiene": "4e0661b03b8e7aca85380ad945e003ab98d287f4ab55e6035fdcc77eed119ed1",
    "gateway.run_turn_runner": "5f6592ae45333e21e8295f72034f0e8db51c1afa7eb3f91cc9ed1c9be833ed10",
    "gateway.run_inbound": "6ff4d0b4c96a1792fa14542505cf683a16d2cf3a461ea7a21fbee2c683fad8a9",
    "gateway.run_busy": "60e6c36be3cf5b2cd7d0a6123e87a832a5c4a0913c756c90a4adbf4dd6320efa",
    "gateway.run_startup": "307c211110b009578f4a2aab6fe81607576b0573fd4007aac641576778cf83e0",
    "gateway.run_notifications": "4f125a7aa04efa4cdb366f47d9a1e93cfcc34e4554b466a569ae3fe7f75b5aa0",
    "cron.scheduler": "41d655b2bc9a63776e277cac7a2ee967c64bcac966d6980c2be3498ca67a3817",
    "cron.scheduler_delivery": "67001a9a2b3b8ad6a0ebbd0e997cb4bd9bc2a0df9657a7f88ef8acd3bac8d48f",
    "agent.runtime_scope": "7d2f434697829fa0c01fc5f76184cbe14b3211035da22d88338d4ff22c3ac48b",
    "gateway.session_persistence": "f2b90d44a8d361874f9c22a0ca5c9af8d9e89e96f64c282f88758bf1a7485c46",
    "persistence_assembly": "987c713bbbb71fdfa1f485a0e80a5ed8d38babd20d341a732015d362b0b97ac8",
    "persistence.authority.runtime": "81077bff361de1c20ff6180cec1edc24fab98ba9dcf640100febff81d65074ac",
    "persistence.sqlite.authority.runtime": "d06a120fadde7163132345b5d0715f134622e8f29503aba8ee6b9b68779485de",
    "persistence.sqlite.authority._admission_store": "f73b5dec6ee68e60e031b865a5a66cdbb3718154b437cde396aedb96e4ecd49c",
    "persistence.sqlite.authority._runtime": "b556c74cced4f1a106958ca79564f4606c09a60ccfda571622831855e5f84c1b",
    "persistence.sqlite.authority._runtime_ends": "4fa895709a3a8fd5b63e601b15443c78cfc40e9716f78526f4e5151dc494cae0",
    "gateway.session_automation": "fe739b5a67233d2ae3edf0c90efa8d978f931f54cd40fea48b0d2dc1a6baeb73",
    "gateway.session_envelope": "0575b986833b2ac435661f8d9fd0de2c09efdd20a7e790c7f7ebf265a2b7f977",
}
CORE_HASHES_0236 = {name: SOURCE_HASHES_0236[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v1.0.3 keeps the v0.23.6 topology but rebinds every source byte.
SOURCE_HASHES_103 = {
    "gateway.platforms.base": "a0c65f56317e8031e068db46d0420298b1e5787a184ac2042307e27feda3d826",
    "gateway.platforms.event": "12645b8461b5618bd84c6dbb86e4699289d2de41dae6a93d6a2e5cb49daca562",
    "gateway.session_ingress": "bc3edc4fbd08deeceef5fd08c666e5b11f75106c9428c0ff4f7785a0bfc70fb0",
    "gateway.session_authority": "6bc3b5b622aab915d673e49374f0a3e4baf11cc7c1ef8a25c879be82b4fd89a0",
    "gateway.session_producer_lifecycle": "336b0cb4978129be591851e8524e53b948c6ffdffd66d9eb6fc4a1e0cec7cf56",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
    "gateway.session_settlement_recovery": "318ac45609a1a963f80f4f1426001e5631fed4bf873d9f2e7053b05b78d0d5d5",
    "gateway.session_runtime_workers": "96940e9426929058a2a8cb69fe4d547ba04f3b31dc23fb9c7d931f87bcbdc478",
    "gateway.session_results": "33d3987ad93c0ed7c71be37d91cb9a9edd1393324048c392b76b4a6c9db04a5e",
    "gateway.session_queued_controls": "1421784a60ae489b699e503ada70bbfc5d7450a6a079cb9b920ad249cc359b4c",
    "gateway.session_ingress_media": "27684d993c6f82ef3417201fc9a910265535067a8cfbbf9f4c7e678955ee2016",
    "gateway.session_retirement": "6fd39433411f2e5c481c7725e4a40cb8e251644d041f48616b0cdd6f2bb8a943",
    "gateway.session_contract": "ed7281cf09315fdfca9bd9af0fd8ba3b212dfe0a4365e398f42c0406d755a168",
    "gateway.bot_loop_guard": "356fd5a990500fe8f409becaeb95e3152be952fddf9c533949ab57d3307bdc49",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "c700ab913b7155f9f93a965d00497bb96e6fa772c77b6558d54595c24cc49e6f",
    "gateway.run_turn_persistence": "e1ee5687df2927af520b5d5e256f25007dc5d7463cfff969c2f8d469874db8b0",
    "gateway.run_turn": "7f81571aec6d01a60839172b69d8a7ba60999ddd86826145213058a614080ddb",
    "gateway.run": "127109014ebf185ef99943ae10b363dcd179d99a84cde4f515ee040c94cd6e08",
    "gateway.run_background": "57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d",
    "gateway.run_turn_prepare": "7e0e64ada314260159646428e16efce097db70d743cdc93d3f748d34a42a2025",
    "gateway.run_turn_hygiene": "b7dd2be1a37fbe8bd2a7b2a73d04c5c8c70f1e7b8527a3dc126464089a438bb9",
    "gateway.run_turn_runner": "cf6db75b397fe7f6474a19550f6b4f7313213aac010d42c4b41f902d26758f7d",
    "gateway.run_inbound": "13d128f95aeb63326dec21d25fa79dd281f7bff6c15950af02b28c2659cddd77",
    "gateway.run_busy": "9c1a2f5a53c9f11b932716a80d0a1887f0cf2141bf4f98860e209e079064a228",
    "gateway.run_startup": "565b7b905403aa40f33dfc6f7db803353ac0379fb6448817e54bcdf87963fecb",
    "gateway.run_notifications": "d8b17ac2af71779b3fc9eea03678efee223aae98d497e1ee671993ad172014d8",
    "cron.scheduler": "0ccfb49b7563785aadc3e1e66ddaa2e319feb3021cd03ab083069493aba19e9a",
    "cron.scheduler_delivery": "1b80f293d19942414a613aacacab081b5961d9bf6ad97b957dbfdcc35a2c1534",
    "agent.runtime_scope": "52c43c5e963d2a94165b302aad8de194a2f0973b212b4c551fe6b17a870088d6",
    "gateway.platforms.base_delivery_ledger": "05d17c27cd3deb6f945326e77cca9d99e18a93f80cec7e725b2d42168dceb1c5",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
    "gateway.session_persistence": "07728d68dad0c5d49d64866b78f2f97f161c98ca0a4c8b3c4d20064cd6a3b662",
    "persistence_assembly": "595f113e58b7ca8bc7c5c52f070c2a5db4ce2fb5812760d1d263c8ff9bd2641b",
    "persistence.core.context": "45b4c51124f4af2482cf36aa24e432b4de07dc4e10480ea71f187206a450d183",
    "persistence.authority.admissions": "0020cb9ee7a0dce57a089652b9bd1fdb33eddf7cf9f312434082f3df6d53a11b",
    "persistence.authority.runtime": "1b0789ff73c3f32a8548af5a94191a466d02fdd2b9d6d84893edf6a3696fd1a3",
    "persistence.sqlite._backend": "614441178f6d614fee88ffee7fadc94e376cd81bb50e869d4b4b0c0ec30ed1d9",
    "persistence.sqlite.authority.admissions": "a7093752ad760a22c5951504040a6280033536a6a2ce0ef15aa89b584031f113",
    "persistence.sqlite.authority.runtime": "b1e49ed81575da2e132fc182f72ceb734702f29f5a3065eccc9e678dc33fe879",
    "persistence.sqlite.authority._admission_store": "e087e6fd17181da502216872d78680635066070ad8246b3ed2fc815ae0bb2c97",
    "persistence.sqlite.authority._runtime": "507eca4e0167bd20337cb370bc4d273ab881dd26a876dbb40399d28b468c37be",
    "persistence.sqlite.authority._runtime_ends": "4fa895709a3a8fd5b63e601b15443c78cfc40e9716f78526f4e5151dc494cae0",
    "persistence.authority.vocabulary": "d744840c65b955cb117182a5abbc57bbe8e6211dd75aae40aadf27ad07fea328",
    "gateway.session_automation": "b04282010cd1b015ac885db205978b5f760d04cc8fcfa84be434ce4d1b16a64c",
    "gateway.session_envelope": "2cc7afce5bb9d2556b3e55d902ef9cea77bbbc79aad7c327508d74affdc70712",
}
CORE_HASHES_103 = {name: SOURCE_HASHES_103[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v1.0.4 keeps the same admission ownership and loaded bindings while
# rebinding the changed Gateway and Persistence source bytes.
SOURCE_HASHES_104 = {
    **SOURCE_HASHES_103,
    "gateway.session_authority": "2ad2568a1dd0f627cda888949729eabb8de31d4d110d5700d54e1ef23cc27531",
    "gateway.session_settlement_recovery": "ea951bd558915169262e504c0390727e2d192e3c6bb407178911bd65b788cc99",
    "gateway.session_runtime_workers": "c48416b3b13ed683d6fb0ddcc96baab89e435a09b1395b5ce6b9d75cee64bf09",
    "gateway.session_ingress_media": "1d415c35e19565b97efea94884cf964c09781e53f612595e135a23a905fd2986",
    "gateway.run": "0aca4c944f6a6ea13369fa490d5bbdcde05da5ccd3ccb4ca5c10c67ecb292e91",
    "gateway.run_background": "7641e2381d6fe8bae770ab293d13cb7e5b0e416ce299d493dd02f55b24344d1c",
    "gateway.run_turn_runner": "8302b5cde49f2e2773cf15e00b087976410f4a798beb07578a9d30480b0fb513",
    "gateway.run_inbound": "66e99b8ed9e10af41dadf5eefc2a6be1570499eeb3df58ed93eeaa7aaea62eb0",
    "gateway.run_startup": "a1f73d2e4b707b49b9a992e14e0b71bba0a916a4389777b5db98d2f52b391c2b",
    "cron.scheduler_delivery": "68fab935a95239fa5fd0cc45864890157e76a961df9702b524e290c2b5ba5f04",
    "gateway.session_persistence": "3e82d9ee52a3c92f65b743ce8ed0638de149da65cd5f9fa9a62fcf34441d527a",
    "persistence.authority.runtime": "cc913f4ae216c13f12711bdf44c608c78a6c85707358cec9dfa1738076a8059d",
    "persistence.sqlite._backend": "368e76200dd48059efb8b9e64928111b4a582df80aab9f53ea0974da130e9504",
}
CORE_HASHES_104 = {name: SOURCE_HASHES_104[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v1.0.8 keeps the v1.0.4 admission topology while rebinding every source byte.
SOURCE_HASHES_108 = {
    "gateway.platforms.base": "5a530433975800ebb2c7eceffc0a125fe8a1ca3da8b1b60ad9219905459ade25",
    "gateway.platforms.event": "f943e465de1509217cb13cf8fc8b81136dad18c40f7268b869c916c712421897",
    "gateway.session_ingress": "accfa3d636ca22bcab6f6b29b2efe8f85c5db8b39db5750080f6274d4ab9c14f",
    "gateway.session_authority": "b499b92aed9aa07ca0050f382d4b2c88f42aebecf816e6da2ae8e03e7d3ae698",
    "gateway.session_producer_lifecycle": "336b0cb4978129be591851e8524e53b948c6ffdffd66d9eb6fc4a1e0cec7cf56",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "597656b8b105a2031f78697aa5e120fd508588612372e1c991ede7086426f115",
    "gateway.session_settlement_recovery": "d49b8fedd3d49169ace90e3cede3f4c7ccc338eb73db8dae8e70becf1d6e356d",
    "gateway.session_runtime_workers": "7f153f93611300f16db1a28bef4c6498eb3bab4945ccf814dd084ca26895a2eb",
    "gateway.session_results": "16bf2b464b07ac779ad87f1aa96a58553d881191bff1cfdc39f64b1773670aaa",
    "gateway.session_queued_controls": "a1470f6ba9a5f2b467a4b5f431c847ac1eb6b8eb89653af14da6a90d56918f37",
    "gateway.session_ingress_media": "9c91d17ade11087b3b32ab3a0aa77c789fdcc9cb4b9313c2e65e9e27210fb570",
    "gateway.session_retirement": "6fd39433411f2e5c481c7725e4a40cb8e251644d041f48616b0cdd6f2bb8a943",
    "gateway.session_contract": "cc966636cf463f3f49c8dcfb1131352e216414ba81b6dea9529a7dfc148682b0",
    "gateway.bot_loop_guard": "a22dd347a8f19e4cf091baed85af8aa50e27b99fb753bf1065eb7fd118b8de2b",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "b7d775c85e13f3c96cc81b2070858ecd569f5127d039d2b5de730597e2063057",
    "gateway.run_turn_persistence": "adce865cd84ad16d65369f714939e25d618688a96bc917899708705109332a1e",
    "gateway.run_turn": "b4eafcecc8088930e056635144a10dadf65acb15c7bae6f32c8934c28a481105",
    "gateway.run": "63addad55b15b1abbef3d09ec1382a795e6fe57844a1ebdd0c8792a55f94358f",
    "gateway.run_background": "d2ff137f51396b9630dd2a570274163f9ec9c8b90342077447b1b5c9f47deed0",
    "gateway.run_turn_prepare": "11fa0fdcfd250b74b86ff0666b4f1b9d28780e46e264ce838a69c9648434ec60",
    "gateway.run_turn_hygiene": "2e8d4503dae080baa5e30a35020329d10e9207300f2fe44ac6d5f6bc99f2ecb3",
    "gateway.run_turn_runner": "d8ffcfe23bcc943da9113e0d4972a0040911bd1dd78335826c344cdfaa69fb8c",
    "gateway.run_inbound": "2a5d961b65d720829f525f2126910319c2e5a93cdd4cf225ac9047cda132b5f9",
    "gateway.run_busy": "04b079616c9462c370bb74084afd73508cfe0239f90d07568f4b157d02988b25",
    "gateway.run_startup": "ce401d57db900476a124fd63186956e57bbc3935204153e6467ecd5fc1a6f83c",
    "gateway.run_notifications": "8124cdabd5f253c43214f9025c3b95c1f7940adc21c30ad0782a52c86a517a22",
    "cron.scheduler": "6ca9a11ad6db104df99757f03c066e22095384ac90890ac7c47c5a34c2740030",
    "cron.scheduler_delivery": "6998285915dbd3675e06bceec6ad4cffc5c6028ef36faec1f77b234f4708a296",
    "agent.runtime_scope": "f94f0a37152b45248a75b36dc85419c135b81d9843b9f1ab94f69f670f51f950",
    "gateway.platforms.base_delivery_ledger": "05d17c27cd3deb6f945326e77cca9d99e18a93f80cec7e725b2d42168dceb1c5",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
    "gateway.session_persistence": "4db53ab7c1b36e7116ae90e591a9110d6b36a0b4436ec0540d5c7dbfb66cf2b5",
    "persistence_assembly": "55da64ce5d4313934ff0037e67a32d17cb883ffaf7c95a68fa111c9dccb498e3",
    "persistence.core.context": "d82013233088d77b1a6da38b145167245392971cb14715e8f2fda33c5d9979d2",
    "persistence.authority.admissions": "b7161f761bb4e00f4b501cc08628eb0665187481475b9d44f8920544651dbe73",
    "persistence.authority.runtime": "783234922051614f416581058d61da8111e823705f140fa1443374b1e28456a4",
    "persistence.sqlite._backend": "837bdd4327fa2f6b220a48c776ca800e21607ce9e47f9efc2fefbef7424ff830",
    "persistence.sqlite.authority.admissions": "b017236e832937a30085e5964a1e7c3633c51b97df276d34f69099188ff03192",
    "persistence.sqlite.authority.runtime": "b1e49ed81575da2e132fc182f72ceb734702f29f5a3065eccc9e678dc33fe879",
    "persistence.sqlite.authority._admission_store": "2c3d17b793bd1384d0244083c5aaaf037def099a3cde1a8d05ef1fe36b021e98",
    "persistence.sqlite.authority._runtime": "1848b7d26b3e867f52e764c7fd4e3910853453104dcf1ffc17628ecb96d3ca1c",
    "persistence.sqlite.authority._runtime_ends": "a174d530b61c6f103493321d7ee141fa7fc1c254331e64b2b0cab3d02f1eb7c2",
    "persistence.authority.vocabulary": "99dc548f8eaa6973beb8ffc106ba8440c05c2ab3502a777310d4664eeffed26a",
    "gateway.session_automation": "011ed8b133ef37dcc5369cd72eadf33ff64a6b82bb49230b84056ccf98c14f1b",
    "gateway.session_envelope": "40720ab535345a7084c795eb7474d928036e00205eaf2db854511a0b9d14ec49",
}
CORE_HASHES_108 = {name: SOURCE_HASHES_108[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v1.1.0 rebinds every verified source byte while keeping the v1.0.8
# admission ownership and loaded bindings.
SOURCE_HASHES_110 = {
    "gateway.platforms.base": "51bc2d1f26c7cc94c184a83c0551f1c5fa0e03da6dc2d33cf817d617ef642d8d",
    "gateway.platforms.event": "94ab6b6f3ea986479466c3f5b96e85781f5c3c39f9dde63550f63e43d9dcdbff",
    "gateway.session_ingress": "47f42762b804526ec42e5f0136bab8c68d7984abf69ebf69168f4307217b347e",
    "gateway.session_authority": "23379fce53f2efa497d30a3a45ec9b83fb9ed6043aa72e5e4c87556465497f6b",
    "gateway.session_producer_lifecycle": "336b0cb4978129be591851e8524e53b948c6ffdffd66d9eb6fc4a1e0cec7cf56",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "81b57dc4a3a91edb9251d85e101656ee0ddacf451c703209dddda1a4c4891522",
    "gateway.session_settlement_recovery": "13c8cadcf26c61a077e0c673f95c49fe83bd69952d92c577fc6ce93f32b585dd",
    "gateway.session_runtime_workers": "bcbaa0655cc2fd56d1d828430a67f33864bb487e58e317fe3045591fdb71ce5e",
    "gateway.session_results": "0100364fab9cddf4ad5e6dbd873b3ac2fa1fe0b956fdf02059270f51e94e7015",
    "gateway.session_queued_controls": "19d34d16e6abd24a83e918ba9fda247bdf9afebbadd83345c34289efbaf853bb",
    "gateway.session_ingress_media": "0b6a879a40fb09f1f647a7bfa846ea6164f5542610c457753e2f35b9a4d379a7",
    "gateway.session_retirement": "6fd39433411f2e5c481c7725e4a40cb8e251644d041f48616b0cdd6f2bb8a943",
    "gateway.session_contract": "cc966636cf463f3f49c8dcfb1131352e216414ba81b6dea9529a7dfc148682b0",
    "gateway.bot_loop_guard": "a22dd347a8f19e4cf091baed85af8aa50e27b99fb753bf1065eb7fd118b8de2b",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "b7d775c85e13f3c96cc81b2070858ecd569f5127d039d2b5de730597e2063057",
    "gateway.run_turn_persistence": "adce865cd84ad16d65369f714939e25d618688a96bc917899708705109332a1e",
    "gateway.run_turn": "82afced1ca3a1fc7fbaa8f8df852259021f55d6a2d06ca13ec43c7e6c907472a",
    "gateway.run": "e9ca1824b7f8450211f9aae3a1a6cf34b318a29c4772c515379f7519a40e6d00",
    "gateway.run_background": "d2ff137f51396b9630dd2a570274163f9ec9c8b90342077447b1b5c9f47deed0",
    "gateway.run_turn_prepare": "2a145c4909e75254c3fdf5451c502b9bed529c4098cb560644eeb2e5f81c17ab",
    "gateway.run_turn_hygiene": "289bd0030c213cbd3519ed3f3789607e3c5df930cc877c2def37bb3c6b820ad1",
    "gateway.run_turn_runner": "c7b4e50ce2f65038e133b081c84263501a9ce799269cffc9d337c6e5fb0ea92e",
    "gateway.run_inbound": "73f64852778dc3bd62d527245bcfc15beb199eff3822707c092107ee6662e4d8",
    "gateway.run_busy": "f23bdf278877d888b29236be5baec163bf7956b918d1069bc09ab523f608c9b6",
    "gateway.run_startup": "99c76fe1b89ec9b4b2a1977924c4ce71a090d54aea4acdd017f4ea77c66edc87",
    "gateway.run_notifications": "8124cdabd5f253c43214f9025c3b95c1f7940adc21c30ad0782a52c86a517a22",
    "cron.scheduler": "2d4a5c53bd532d2f1b415ed061ee8afa1c38d16830c34792cfeea8e84171854d",
    "cron.scheduler_delivery": "22dadd4617ce12d3b5a9833f12b5be9592a7afa71afdad97b8a6b4437efd911e",
    "agent.runtime_scope": "44a419bfc2d18a8abfa698e745b9d2cab49cf9ef3a64f5504ec2030d631b4df0",
    "gateway.platforms.base_delivery_ledger": "828cef55cbe209632f24261b5262fdafbd4e3b253c669073359661c8099ca5e7",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
    "gateway.session_persistence": "b7cc643679ec8da84580fc4380c232e036d73d107ba36fbd308917790f17bd2c",
    "persistence_assembly": "55da64ce5d4313934ff0037e67a32d17cb883ffaf7c95a68fa111c9dccb498e3",
    "persistence.core.context": "d82013233088d77b1a6da38b145167245392971cb14715e8f2fda33c5d9979d2",
    "persistence.authority.admissions": "21bf0a7db673afeb36b8c16d2a94f98678e32b6a54612edbf16b5c793b8aecfe",
    "persistence.authority.runtime": "783234922051614f416581058d61da8111e823705f140fa1443374b1e28456a4",
    "persistence.sqlite._backend": "837bdd4327fa2f6b220a48c776ca800e21607ce9e47f9efc2fefbef7424ff830",
    "persistence.sqlite.authority.admissions": "1a9376fd5390737605de98af5dd0ed96a5974642ad12c1574e1816f36fbe48be",
    "persistence.sqlite.authority.runtime": "b1e49ed81575da2e132fc182f72ceb734702f29f5a3065eccc9e678dc33fe879",
    "persistence.sqlite.authority._admission_store": "4eed36ce7ac8500ae514c0ff9dc6591bb028562daeb03562cc057ae5dbcedfb2",
    "persistence.sqlite.authority._runtime": "dcf7d614b9c20a34eccf2bdbee0a56d014e32ccd6ccf08aaf5c469ba6e4e2310",
    "persistence.sqlite.authority._runtime_ends": "a174d530b61c6f103493321d7ee141fa7fc1c254331e64b2b0cab3d02f1eb7c2",
    "persistence.authority.vocabulary": "99dc548f8eaa6973beb8ffc106ba8440c05c2ab3502a777310d4664eeffed26a",
    "gateway.session_automation": "229dec14dbeee01a5e1964fad749de384a68b19f5960db458fe169adf10f9ef4",
    "gateway.session_envelope": "40720ab535345a7084c795eb7474d928036e00205eaf2db854511a0b9d14ec49",
}
CORE_HASHES_110 = {name: SOURCE_HASHES_110[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v1.1.1 keeps the v1.1.0 admission ownership and loaded bindings while
# rebinding the source files that changed between the two tags.
SOURCE_HASHES_111 = {
    "gateway.platforms.base": "51bc2d1f26c7cc94c184a83c0551f1c5fa0e03da6dc2d33cf817d617ef642d8d",
    "gateway.platforms.event": "9e3fbb072b0b6adca757a509b5c60d63f5b3dabe822d67a0f578540b64a7e0c1",
    "gateway.session_ingress": "cd66483d1dd10334787ca9f7a39a988792c293edc02a975e70cdd1a974c0aa3a",
    "gateway.session_authority": "0a431a5544ee821b6ed287979addb0ed5b12c3829c5090184c022f4fdb1a5f20",
    "gateway.session_producer_lifecycle": "336b0cb4978129be591851e8524e53b948c6ffdffd66d9eb6fc4a1e0cec7cf56",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "81b57dc4a3a91edb9251d85e101656ee0ddacf451c703209dddda1a4c4891522",
    "gateway.session_settlement_recovery": "13c8cadcf26c61a077e0c673f95c49fe83bd69952d92c577fc6ce93f32b585dd",
    "gateway.session_runtime_workers": "bcbaa0655cc2fd56d1d828430a67f33864bb487e58e317fe3045591fdb71ce5e",
    "gateway.session_results": "0100364fab9cddf4ad5e6dbd873b3ac2fa1fe0b956fdf02059270f51e94e7015",
    "gateway.session_queued_controls": "19d34d16e6abd24a83e918ba9fda247bdf9afebbadd83345c34289efbaf853bb",
    "gateway.session_ingress_media": "6cf823dee7c8e30d7a7a586da1b47d1e0abf4828090660800b215930240893a6",
    "gateway.session_retirement": "6fd39433411f2e5c481c7725e4a40cb8e251644d041f48616b0cdd6f2bb8a943",
    "gateway.session_contract": "cc966636cf463f3f49c8dcfb1131352e216414ba81b6dea9529a7dfc148682b0",
    "gateway.bot_loop_guard": "a22dd347a8f19e4cf091baed85af8aa50e27b99fb753bf1065eb7fd118b8de2b",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "b7d775c85e13f3c96cc81b2070858ecd569f5127d039d2b5de730597e2063057",
    "gateway.run_turn_persistence": "adce865cd84ad16d65369f714939e25d618688a96bc917899708705109332a1e",
    "gateway.run_turn": "82afced1ca3a1fc7fbaa8f8df852259021f55d6a2d06ca13ec43c7e6c907472a",
    "gateway.run": "e9ca1824b7f8450211f9aae3a1a6cf34b318a29c4772c515379f7519a40e6d00",
    "gateway.run_background": "d2ff137f51396b9630dd2a570274163f9ec9c8b90342077447b1b5c9f47deed0",
    "gateway.run_turn_prepare": "2a145c4909e75254c3fdf5451c502b9bed529c4098cb560644eeb2e5f81c17ab",
    "gateway.run_turn_hygiene": "289bd0030c213cbd3519ed3f3789607e3c5df930cc877c2def37bb3c6b820ad1",
    "gateway.run_turn_runner": "f51fba3ae30f396725a2c8745d0a32525b83036d7ada68ae971d213ad972f4c9",
    "gateway.run_inbound": "73f64852778dc3bd62d527245bcfc15beb199eff3822707c092107ee6662e4d8",
    "gateway.run_busy": "f23bdf278877d888b29236be5baec163bf7956b918d1069bc09ab523f608c9b6",
    "gateway.run_startup": "99c76fe1b89ec9b4b2a1977924c4ce71a090d54aea4acdd017f4ea77c66edc87",
    "gateway.run_notifications": "8124cdabd5f253c43214f9025c3b95c1f7940adc21c30ad0782a52c86a517a22",
    "cron.scheduler": "2d4a5c53bd532d2f1b415ed061ee8afa1c38d16830c34792cfeea8e84171854d",
    "cron.scheduler_delivery": "22dadd4617ce12d3b5a9833f12b5be9592a7afa71afdad97b8a6b4437efd911e",
    "agent.runtime_scope": "44a419bfc2d18a8abfa698e745b9d2cab49cf9ef3a64f5504ec2030d631b4df0",
    "gateway.platforms.base_delivery_ledger": "828cef55cbe209632f24261b5262fdafbd4e3b253c669073359661c8099ca5e7",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
    "gateway.session_persistence": "b7cc643679ec8da84580fc4380c232e036d73d107ba36fbd308917790f17bd2c",
    "persistence_assembly": "55da64ce5d4313934ff0037e67a32d17cb883ffaf7c95a68fa111c9dccb498e3",
    "persistence.core.context": "d82013233088d77b1a6da38b145167245392971cb14715e8f2fda33c5d9979d2",
    "persistence.authority.admissions": "21bf0a7db673afeb36b8c16d2a94f98678e32b6a54612edbf16b5c793b8aecfe",
    "persistence.authority.runtime": "783234922051614f416581058d61da8111e823705f140fa1443374b1e28456a4",
    "persistence.sqlite._backend": "837bdd4327fa2f6b220a48c776ca800e21607ce9e47f9efc2fefbef7424ff830",
    "persistence.sqlite.authority.admissions": "1a9376fd5390737605de98af5dd0ed96a5974642ad12c1574e1816f36fbe48be",
    "persistence.sqlite.authority.runtime": "b1e49ed81575da2e132fc182f72ceb734702f29f5a3065eccc9e678dc33fe879",
    "persistence.sqlite.authority._admission_store": "4eed36ce7ac8500ae514c0ff9dc6591bb028562daeb03562cc057ae5dbcedfb2",
    "persistence.sqlite.authority._runtime": "dcf7d614b9c20a34eccf2bdbee0a56d014e32ccd6ccf08aaf5c469ba6e4e2310",
    "persistence.sqlite.authority._runtime_ends": "a174d530b61c6f103493321d7ee141fa7fc1c254331e64b2b0cab3d02f1eb7c2",
    "persistence.authority.vocabulary": "99dc548f8eaa6973beb8ffc106ba8440c05c2ab3502a777310d4664eeffed26a",
    "gateway.session_automation": "478ff470fd3ee77095ee686095bf08532bb65adf2aa143af3d255b4b4c2251d7",
    "gateway.session_envelope": "40720ab535345a7084c795eb7474d928036e00205eaf2db854511a0b9d14ec49",
}
CORE_HASHES_111 = {name: SOURCE_HASHES_111[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v1.1.2 keeps the v1.1.1 admission ownership and loaded bindings while
# rebinding the source files that changed between the two tags.
SOURCE_HASHES_112 = {
    "gateway.platforms.base": "51bc2d1f26c7cc94c184a83c0551f1c5fa0e03da6dc2d33cf817d617ef642d8d",
    "gateway.platforms.event": "5f9af733dae784ad36fc74a69163471f54ccf5a2d3261b1b6b3563e8e467f16a",
    "gateway.session_ingress": "483925a19df04e9ac4fb1b0b882d52e1b9c01fcb178e1ff688c89dfa42d1e5ad",
    "gateway.session_authority": "bad0dd53f22f341f46215bdde476b8aadd9cd0d1ffafd2feece69900cd106d7a",
    "gateway.session_producer_lifecycle": "336b0cb4978129be591851e8524e53b948c6ffdffd66d9eb6fc4a1e0cec7cf56",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "81b57dc4a3a91edb9251d85e101656ee0ddacf451c703209dddda1a4c4891522",
    "gateway.session_settlement_recovery": "62b47c2c4c7ed013b89c45700e15dbaf8579112352d742cd42306f0dd1d0af2e",
    "gateway.session_runtime_workers": "bcbaa0655cc2fd56d1d828430a67f33864bb487e58e317fe3045591fdb71ce5e",
    "gateway.session_results": "0100364fab9cddf4ad5e6dbd873b3ac2fa1fe0b956fdf02059270f51e94e7015",
    "gateway.session_queued_controls": "19d34d16e6abd24a83e918ba9fda247bdf9afebbadd83345c34289efbaf853bb",
    "gateway.session_ingress_media": "8247f682634d784160244fce3644a04bd50f349910bb6361ca9ed7bc877c621c",
    "gateway.session_retirement": "6fd39433411f2e5c481c7725e4a40cb8e251644d041f48616b0cdd6f2bb8a943",
    "gateway.session_contract": "6ab98d649a90296a057b83fb300b85be3c79ad18202ac4c767d6d639bcde6cf1",
    "gateway.bot_loop_guard": "a22dd347a8f19e4cf091baed85af8aa50e27b99fb753bf1065eb7fd118b8de2b",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "83886a7ecc3961abb8955d4961c894fa0a8d5dcf3eaa2edbe1bacfa417c5395b",
    "gateway.run_turn_persistence": "adce865cd84ad16d65369f714939e25d618688a96bc917899708705109332a1e",
    "gateway.run_turn": "82afced1ca3a1fc7fbaa8f8df852259021f55d6a2d06ca13ec43c7e6c907472a",
    "gateway.run": "74e49ff9bd4f3a19e5ebb09af6e6d92ae00c914574299fa73e9b9a5af498a01d",
    "gateway.run_background": "d2ff137f51396b9630dd2a570274163f9ec9c8b90342077447b1b5c9f47deed0",
    "gateway.run_turn_prepare": "2a145c4909e75254c3fdf5451c502b9bed529c4098cb560644eeb2e5f81c17ab",
    "gateway.run_turn_hygiene": "4a0440672a80f37a3728119a991d80daa34054f9c6854cbf0653dcb56e30141c",
    "gateway.run_turn_runner": "39df8224c7b4219202862ff1400d649937c4c474ef5da37bb8d25c6a1c2f0201",
    "gateway.run_inbound": "aa5864932afcad12d669a47df6fd8f9eca0d13701c66224c04ab9560f8bde4d2",
    "gateway.run_busy": "f23bdf278877d888b29236be5baec163bf7956b918d1069bc09ab523f608c9b6",
    "gateway.run_startup": "ef68331be9b0e7f9f7c7da82a074ea1410f324826a289537a6d149113315e377",
    "gateway.run_notifications": "323b26e5bfbffbba0dea398cc9953fdf06947535a15af73f71e9db3146f20d7f",
    "cron.scheduler": "2d4a5c53bd532d2f1b415ed061ee8afa1c38d16830c34792cfeea8e84171854d",
    "cron.scheduler_delivery": "22dadd4617ce12d3b5a9833f12b5be9592a7afa71afdad97b8a6b4437efd911e",
    "agent.runtime_scope": "44a419bfc2d18a8abfa698e745b9d2cab49cf9ef3a64f5504ec2030d631b4df0",
    "gateway.platforms.base_delivery_ledger": "828cef55cbe209632f24261b5262fdafbd4e3b253c669073359661c8099ca5e7",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
    "gateway.session_persistence": "b7cc643679ec8da84580fc4380c232e036d73d107ba36fbd308917790f17bd2c",
    "persistence_assembly": "cb2a80a12aa4996edc7b555878616835a0c9236c13dcac855e857f3f197272ff",
    "persistence.core.context": "fc8d73656a48e7015e895da83d3f39808248dae4a4a28d9dd90bd25cc7c82d08",
    "persistence.authority.admissions": "ce22035b4a7a2e80ba387c3ac0637d0678706491b92c8512cff1eea4d4e87779",
    "persistence.authority.runtime": "7fc97f7259b3db6136f96e67e439d20efc287ba37e775d6bab21008e204693e9",
    "persistence.sqlite._backend": "837bdd4327fa2f6b220a48c776ca800e21607ce9e47f9efc2fefbef7424ff830",
    "persistence.sqlite.authority.admissions": "28b085f14444df0d2c19609cc4af84d6d9747709898ff53b6ad6f3e4a280b38f",
    "persistence.sqlite.authority.runtime": "b1e49ed81575da2e132fc182f72ceb734702f29f5a3065eccc9e678dc33fe879",
    "persistence.sqlite.authority._admission_store": "ed9755781d598d52f3fd7dc14e571c0b452b706d5241ba56c7c9f63d68a846cf",
    "persistence.sqlite.authority._runtime": "9ed798b8f4b4d4a2c586c002dc016feb17ef671785ea5558fc26cc535fea59b8",
    "persistence.sqlite.authority._runtime_ends": "a174d530b61c6f103493321d7ee141fa7fc1c254331e64b2b0cab3d02f1eb7c2",
    "persistence.authority.vocabulary": "76c1394d8d4f92e17ca6c463cdc70b65157b716d203f7c8d0e85e3e513af9f86",
    "gateway.session_automation": "be01347967dea492bce3382d4d7d8bcf0a24cebded16000c9c3148c375735d6f",
    "gateway.session_envelope": "13635a5a03473a30bdde604a8c03cafa16aefe2f334c3f2e113d39068b8059ab",
}
CORE_HASHES_112 = {name: SOURCE_HASHES_112[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v1.0.2 keeps the v1.0.3 admission ownership and loaded bindings while
# pinning the released tag bytes.  The semver release predates the v1.0.3
# config-schema migration, so it is a separate whole-file cohort.
SOURCE_HASHES_102 = {
    "gateway.platforms.base": "a71c6219891569b6dd9988b07f13f312027ba439d0471703636082e0b25a6abd",
    "gateway.platforms.event": "7fa8479bd9691d98ac77bfc78bf2210a8efa27407b822ad2ace758fe92da1d33",
    "gateway.session_ingress": "1ef49e28cb5a215ae3144148e4d15faf32d3cf1aed41a79e4407f1b6bd906ab4",
    "gateway.session_authority": "4c61c4bdd433fe7f500399552cb10c8ab896188a407e869d4e1be6d2332e57db",
    "gateway.session_producer_lifecycle": "336b0cb4978129be591851e8524e53b948c6ffdffd66d9eb6fc4a1e0cec7cf56",
    "gateway.platforms.base_post_delivery": "7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df",
    "gateway.run_turn_followup_ack": "f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283",
    "gateway.session_settlement_recovery": "318ac45609a1a963f80f4f1426001e5631fed4bf873d9f2e7053b05b78d0d5d5",
    "gateway.session_runtime_workers": "96940e9426929058a2a8cb69fe4d547ba04f3b31dc23fb9c7d931f87bcbdc478",
    "gateway.session_results": "33d3987ad93c0ed7c71be37d91cb9a9edd1393324048c392b76b4a6c9db04a5e",
    "gateway.session_queued_controls": "1421784a60ae489b699e503ada70bbfc5d7450a6a079cb9b920ad249cc359b4c",
    "gateway.session_ingress_media": "27684d993c6f82ef3417201fc9a910265535067a8cfbbf9f4c7e678955ee2016",
    "gateway.session_retirement": "6fd39433411f2e5c481c7725e4a40cb8e251644d041f48616b0cdd6f2bb8a943",
    "gateway.session_contract": "ed7281cf09315fdfca9bd9af0fd8ba3b212dfe0a4365e398f42c0406d755a168",
    "gateway.bot_loop_guard": "356fd5a990500fe8f409becaeb95e3152be952fddf9c533949ab57d3307bdc49",
    "gateway.bot_peer_notices": "671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6",
    "gateway.authz_mixin": "c700ab913b7155f9f93a965d00497bb96e6fa772c77b6558d54595c24cc49e6f",
    "gateway.run_turn_persistence": "c80c7ad9cb5936f06c35f7b4b122eb4c5058ce47404f6c57d977cea6bcd965a8",
    "gateway.run_turn": "76e55ee8689a61278171a609275130e0b10866fae8237be648bb36c221a93695",
    "gateway.run": "127c43dc60c96597be43ad519530b607a539ec15fb736d546cf0e3e94e392271",
    "gateway.run_background": "57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d",
    "gateway.run_turn_prepare": "450750ba0a15233338bf8462d3a0a1de4b8d120c4918852c2f150424e3a7c04a",
    "gateway.run_turn_hygiene": "249444b2657e46e7c742e21b190888d83092c24eb87654ef6c4e90e892ae7040",
    "gateway.run_turn_runner": "ef403e21001fbfb3a0d8368f8586aaa014aed6cd45da0f48ce8e7286a8fc445d",
    "gateway.run_inbound": "23cf2dba321d2a28dd299e473c452aedaab31d771b7cbd4a46a44a61733c5563",
    "gateway.run_busy": "f84d61cbc489b26a2cb4b14c071eed06f156dbd1440f5f8467775775706983f3",
    "gateway.run_startup": "a9ea477c38fcba676667527633035164e5e70927a304af62f0e167972100374e",
    "gateway.run_notifications": "b63ed426d14f80adb9ae4c8894f7ea52c251e41e3e176b85ed5ca32af8525fdd",
    "cron.scheduler": "0ccfb49b7563785aadc3e1e66ddaa2e319feb3021cd03ab083069493aba19e9a",
    "cron.scheduler_delivery": "1b80f293d19942414a613aacacab081b5961d9bf6ad97b957dbfdcc35a2c1534",
    "agent.runtime_scope": "52c43c5e963d2a94165b302aad8de194a2f0973b212b4c551fe6b17a870088d6",
    "gateway.platforms.base_delivery_ledger": "8c8aefe86a6ec3bc05f77136f26bfb2b3d6f82cf7d533777e9ea5da26e6bdee0",
    "gateway.platforms.base_session_command": "d59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33",
    "gateway.session_persistence": "6f4ed0661f4bd5b14cca4757aa96cbc3dde8bfa4da74a61da35d039baaaa432b",
    "persistence_assembly": "595f113e58b7ca8bc7c5c52f070c2a5db4ce2fb5812760d1d263c8ff9bd2641b",
    "persistence.core.context": "45b4c51124f4af2482cf36aa24e432b4de07dc4e10480ea71f187206a450d183",
    "persistence.authority.admissions": "0020cb9ee7a0dce57a089652b9bd1fdb33eddf7cf9f312434082f3df6d53a11b",
    "persistence.authority.runtime": "1b0789ff73c3f32a8548af5a94191a466d02fdd2b9d6d84893edf6a3696fd1a3",
    "persistence.sqlite._backend": "614441178f6d614fee88ffee7fadc94e376cd81bb50e869d4b4b0c0ec30ed1d9",
    "persistence.sqlite.authority.admissions": "a7093752ad760a22c5951504040a6280033536a6a2ce0ef15aa89b584031f113",
    "persistence.sqlite.authority.runtime": "b1e49ed81575da2e132fc182f72ceb734702f29f5a3065eccc9e678dc33fe879",
    "persistence.sqlite.authority._admission_store": "e087e6fd17181da502216872d78680635066070ad8246b3ed2fc815ae0bb2c97",
    "persistence.sqlite.authority._runtime": "507eca4e0167bd20337cb370bc4d273ab881dd26a876dbb40399d28b468c37be",
    "persistence.sqlite.authority._runtime_ends": "4fa895709a3a8fd5b63e601b15443c78cfc40e9716f78526f4e5151dc494cae0",
    "persistence.authority.vocabulary": "d744840c65b955cb117182a5abbc57bbe8e6211dd75aae40aadf27ad07fea328",
    "gateway.session_automation": "a07ff3f3ef9e725d1f3a0beebf559302cf5145e872805d46e7858fee1713e16a",
    "gateway.session_envelope": "c7b128d7b4b72758652e3b70b1cb92751ff71659846d9fec6fd17758fb1fc1ca",
    "gateway.profile_scope_prefetch": "8c162f247f1f4bc01526d4ea1fa1934237ab60889a907ede817fb732ab5c4216",
    "gateway.run_turn_runner_approval_transport": "6c0e8ee54c7892ff59802b62b9a51919a7798c1d1582fe07c706ff36e09a8355",
}
CORE_HASHES_102 = {name: SOURCE_HASHES_102[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# v1.0.1 (1432f26bd6df) has the same admission bytes as v1.0.2. Keep a
# distinct contract object so dispatch cannot silently collapse the two.
SOURCE_HASHES_101 = dict(SOURCE_HASHES_102)
CORE_HASHES_101 = {name: SOURCE_HASHES_101[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
# Exact rendered bytes produced by decomposed_ownership.render for the pinned
# clean v0.23.0 sources and HFC 5.0.17. A full installer render is too costly
# on a terminal admission request; the project test proves these hashes are
# byte-for-byte equivalent to that render and rejects mixed/drifted files.
RENDER_VERSION_0230 = "completion-native-fallthrough-v3"
EXPECTED_RENDERED_HASHES_0230 = {
    "gateway/run.py": "f2eabc2972822df232375a4e32b22e79daafcec9bc2f66a6cfb305c255cf11d3",
    "gateway/run_background.py": "7702a2b46dd13acfe82c2bbc0fecff63761498ba0ca257fcddcf21cea0288f54",
    "gateway/run_turn.py": "167dde1ba8a25837919bd54c23cc99982a182e2324244345962999ee706eaeda",
    "gateway/run_turn_persistence.py": "060d37dd63e4577ac6835bb51ebdbe688566460f872294f59185afd42021d553",
    "gateway/run_turn_prepare.py": "71512a46ac5f361eb75ff3c455ada7f8486e2f28a12fec30fe8e8f7f90f44461",
    "gateway/run_turn_hygiene.py": "ce9d47df93e786da4547b2bf019e608bf553f893c877a6d2d22c72a05da4cf64",
    "gateway/run_turn_runner.py": "8b095313fa2d921f04baa88bd8e2b73e93e964b250414508d1752f7ad1b7ef97",
    "gateway/run_inbound.py": "974d23c4a4dc4dc07e532b06b75a130ac8edbf56a6a2239a0754ad591051c93f",
    "gateway/run_busy.py": "a5ea46067ed52619821a8e84101cc2ab49d44085abcd40556819e2d61b8dcc29",
    "gateway/run_startup.py": "68f549a53eebfd578002b748e6454a21229a312495bc5405cae0a633eb88c17d",
    "gateway/run_notifications.py": "e156bced1c28743477f6c405aa833f40b9ef5836ac258a7b1705ec6b7a056c71",
    "cron/scheduler.py": "b5956a54f05a8d360b9652149cae0f603e92bc52bb4a5af2b911fbd457f98470",
    "cron/scheduler_delivery.py": "09ed28e78e0230c87070c3159f669155a13050405e162d9817a312196c0ad4ce",
    "gateway/platforms/base.py": "fbec459568bc66d231514ea172fe10f127a5861197043760769d2cf9552cb9e3",
}
EXPECTED_RENDERED_HASHES_0231 = {
    "cron/scheduler.py": "f9ceb83475ba1e7518f43ef99116662b28acb3b39316d18908c0c5dc4fd43e97",
    "cron/scheduler_delivery.py": "e6d39a796c3c1323f0f4feb66cc033ed567a3814cb9bf523772cd70cbcf6be1a",
    "gateway/platforms/base.py": "d28fc2cc7ef2aed64846c2193d8d553f16f0049d5319e0acb7b4fc184e46edc0",
    "gateway/run.py": "680c3c2cea322293f10ed52dd5a98546128a971623bad2d03c0e53052c649fb2",
    "gateway/run_background.py": "18fdb6a7fe408361544eca51d15659ec868d02876abce6866bc139bc454ff27f",
    "gateway/run_busy.py": "f719aa55835dcff95fcea079d6359d8589916636480df21840fd0229f870774b",
    "gateway/run_inbound.py": "971d77238832d34371a4abcb5873712342949f959756b4a9847d6e838d8fa7f4",
    "gateway/run_notifications.py": "e156bced1c28743477f6c405aa833f40b9ef5836ac258a7b1705ec6b7a056c71",
    "gateway/run_startup.py": "b3d0bb622929a25a6aa9324ede42cf42f16948acf53f8a047bccec66068292fd",
    "gateway/run_turn.py": "54293798abe7c36b9e2dc1d37c0f128786e58f5c1d161bbb8def1585ba57a276",
    "gateway/run_turn_hygiene.py": "ce9d47df93e786da4547b2bf019e608bf553f893c877a6d2d22c72a05da4cf64",
    "gateway/run_turn_persistence.py": "bb77aae0da9cc392a5d7df294c10806c7434eff26acc419696209fe5cb12c0e6",
    "gateway/run_turn_prepare.py": "63fdc7cbdf694e7b7a22b309dd99f131b23adf0e606e107c608d895b2a24edda",
    "gateway/run_turn_runner.py": "cce4d90a451b27d439a78eb8f4259620d0e5b19bce88298ea5a8546d7e0fa3a5",
}
EXPECTED_RENDERED_HASHES_0232 = {
    "cron/scheduler.py": "16a04e47b6a117f1f6693e7eb74eb1cfbdc400902614572f74bc5e974144262b",
    "cron/scheduler_delivery.py": "25db18d93339eb062b0227223dac229094a75123e3036eb5eb2a1c08a58c3ef1",
    "gateway/platforms/base.py": "1fa3aa63be24b331a73a50174460d9db59e1d82f7abe41e89ea3577f976d1d97",
    "gateway/run.py": "286925a9fb47f11c805eb0a7df67343821fb3305fda1ecea42bbad265e5e4c31",
    "gateway/run_background.py": "728fa3f938460e0f8eb984e7cf669dc9c09c794523e53d52c9e63f07c8ca26ad",
    "gateway/run_busy.py": "0545adfe78b4f2384a4135371b7a42744653b3a1af564b99b3f9d8d3d46cf896",
    "gateway/run_inbound.py": "972be2bad98e189d3573a7ecf1bd0e40362c39737a92c7e7d53787cf802322a5",
    "gateway/run_notifications.py": "cfd4dfbd44898d6d1b8007476b1e6c6b3adbc940b4ac15e3d88fde9001ffe1b9",
    "gateway/run_startup.py": "2de33dac9647e78b94f8642fcbe5abb5a98e5472c8929aebec4fcd96f3a430ed",
    "gateway/run_turn.py": "eb7c05a99fd70793cd881251a2a354b9c8eaa74382469c42e1de7788668cdbb2",
    "gateway/run_turn_hygiene.py": "ce9d47df93e786da4547b2bf019e608bf553f893c877a6d2d22c72a05da4cf64",
    "gateway/run_turn_persistence.py": "7d3b64ccb0d3a6763f91d1d418a4a8378c8e19a13b9bd639d9fa11bcea6f0294",
    "gateway/run_turn_prepare.py": "df1799aca1a0a094ec91bc0a74a9dc0136f3a5a90cb5ef75b780ef56e772cd67",
    "gateway/run_turn_runner.py": "98e0d54dfc6944afb3bb36e3b775f3b80154d2ce17a3e2f086281500155b2275",
}
EXPECTED_RENDERED_HASHES_0233 = {
    "cron/scheduler.py": "3e62309da97546e4edf5cd5dcfe20af887a6467da3f7d6bf7f6ea1cc1678d96a",
    "cron/scheduler_delivery.py": "25db18d93339eb062b0227223dac229094a75123e3036eb5eb2a1c08a58c3ef1",
    "gateway/platforms/base.py": "1fa3aa63be24b331a73a50174460d9db59e1d82f7abe41e89ea3577f976d1d97",
    "gateway/run.py": "6e8585f22f61d2c70a43bade1c212448ae9388d6a68c47a3a307dbe3833d1d97",
    "gateway/run_background.py": "57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d",
    "gateway/run_busy.py": "7c87e0355228a12a9e8e807f7e4b7c0ffc29f2493eea9b494db4e304e156acbc",
    "gateway/run_inbound.py": "dc19a76e4bd52fe392741ea5ed272e72916d7f5b305e9a6221baffcb79cc962c",
    "gateway/run_notifications.py": "4c430265d8ab8e07a06a4ab4230af18387f7da673df0e7f1ee2edea805fc3cac",
    "gateway/run_startup.py": "2de33dac9647e78b94f8642fcbe5abb5a98e5472c8929aebec4fcd96f3a430ed",
    "gateway/run_turn.py": "eb7c05a99fd70793cd881251a2a354b9c8eaa74382469c42e1de7788668cdbb2",
    "gateway/run_turn_hygiene.py": "b5e59f36c1cefa1aacf19ff272e0603aadac200417e4cf84365559145a1204c4",
    "gateway/run_turn_persistence.py": "99911c03f9459480d947e13d4c0a94f095762bc8a3a544a01d0ad34461c32166",
    "gateway/run_turn_prepare.py": "5ff3ab81b38d019b8568126dcfb24424db0553c377fdbaeff9b19ce8b42f4848",
    "gateway/run_turn_runner.py": "545a2f6d3f38c38a84fb7a67ca96a99f59871602028bb29772b854f432d75346",
}
EXPECTED_RENDERED_HASHES_0234 = {
    "cron/scheduler.py": "111bb5768c9bf576d938535136eb37fd1f9074b37fea02e36a0b2c066380d285",
    "cron/scheduler_delivery.py": "25db18d93339eb062b0227223dac229094a75123e3036eb5eb2a1c08a58c3ef1",
    "gateway/platforms/base.py": "1fa3aa63be24b331a73a50174460d9db59e1d82f7abe41e89ea3577f976d1d97",
    "gateway/run.py": "cadcb61e751d3f6f9bd5fca4a8260ff087982db6d6f6230534d77959ab55e294",
    "gateway/run_background.py": "57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d",
    "gateway/run_busy.py": "7c87e0355228a12a9e8e807f7e4b7c0ffc29f2493eea9b494db4e304e156acbc",
    "gateway/run_inbound.py": "dc19a76e4bd52fe392741ea5ed272e72916d7f5b305e9a6221baffcb79cc962c",
    "gateway/run_notifications.py": "4c430265d8ab8e07a06a4ab4230af18387f7da673df0e7f1ee2edea805fc3cac",
    "gateway/run_startup.py": "18b7e6464f70db7b4f940c93e7a4a853f657bf20c44d507aa9a6d7526748a221",
    "gateway/run_turn.py": "eb7c05a99fd70793cd881251a2a354b9c8eaa74382469c42e1de7788668cdbb2",
    "gateway/run_turn_hygiene.py": "b5e59f36c1cefa1aacf19ff272e0603aadac200417e4cf84365559145a1204c4",
    "gateway/run_turn_persistence.py": "99911c03f9459480d947e13d4c0a94f095762bc8a3a544a01d0ad34461c32166",
    "gateway/run_turn_prepare.py": "5ff3ab81b38d019b8568126dcfb24424db0553c377fdbaeff9b19ce8b42f4848",
    "gateway/run_turn_runner.py": "545a2f6d3f38c38a84fb7a67ca96a99f59871602028bb29772b854f432d75346",
}
EXPECTED_RENDERED_HASHES_0235 = {
    **EXPECTED_RENDERED_HASHES_0234,
    "cron/scheduler.py": "3b62bb315efa2f9adb7f860aa16a2de097f0cb7464aee05ab14457082a9676e3",
    "cron/scheduler_delivery.py": "ab91acf22d430c351429c0b1c8c06aedd410cfceabbb602fbb19505e0430dfa2",
    "gateway/run.py": "34af97f5f89e8d2ff5a8e70e41764378785b6a4063283582f1355d5efaa0b670",
    "gateway/run_busy.py": "66d0cf7b33888066e5f3c1264c0742920d8019e35687c76d0e55a4e0fe8cbf0a",
    "gateway/run_notifications.py": "852eeb93f8da00c070774599e2cad969a15021e6595b151d186a53f058798cbc",
    "gateway/run_startup.py": "54e037df33f48bd54475995da4b4b9c32cae240ec09b27b3210efc70a30e2914",
    "gateway/run_turn.py": "f3fca5dc97717c41d0fa23dff7f8b8b06311dddd63578d5eb3f4d691797b9530",
}
EXPECTED_RENDERED_HASHES_0236 = {
    **EXPECTED_RENDERED_HASHES_0235,
    "cron/scheduler.py": "41d655b2bc9a63776e277cac7a2ee967c64bcac966d6980c2be3498ca67a3817",
    "cron/scheduler_delivery.py": "befca82e6d75d0083bdd47dd3b5aa582f93fa9066978d560bfa96f1d0ac8f94a",
    "gateway/platforms/base.py": "b096243231a8e397a2a79a3d79ac2c2867276359533fbceb6687e6f2a23b2b51",
    "gateway/run.py": "3362a6e3ed4f659d823503ef18ef14ed8b2f05dc4ce71f5eac06404fccdcc2a3",
    "gateway/run_busy.py": "71b905f958c617a5b17bf6a6e9bf16089311bbc3e70b782296d0b5d4fdeea26b",
    "gateway/run_inbound.py": "71316f3e3bef138d8db7a8bd0403c3757aab71a4ead0f3f1aa14f1ccf719b7d3",
    "gateway/run_notifications.py": "ded77bca722d82c12e778982d1d91f6a34af545292583ed4974ca88901971a80",
    "gateway/run_startup.py": "1564a81de8eab262d37f28cb4a451992773f80c793d093cb7bfb3dfafbcbd8cc",
    "gateway/run_turn.py": "c9d530c99957d8db841c4ac647781541ac1b826bbda3a0012a329ea5f633191b",
    "gateway/run_turn_hygiene.py": "4e0661b03b8e7aca85380ad945e003ab98d287f4ab55e6035fdcc77eed119ed1",
    "gateway/run_turn_persistence.py": "daf18f4e8b88dd2ef045b39aac0240885c103095fedb1b8d4e4a92be1ce5c2a1",
    "gateway/run_turn_prepare.py": "fe52a4501a4f0e350fba3ee6cdea920c4a9fc8d9ae85433e7b6a42bbd28b8b73",
    "gateway/run_turn_runner.py": "740bcad382cf9947b8b93d0b08d5656c458113d761b5e20ef2ea6cf04fb5c4b9",
}
EXPECTED_RENDERED_HASHES_103: dict[str, str] = {
    **EXPECTED_RENDERED_HASHES_0236,
    'cron/scheduler.py': '0ccfb49b7563785aadc3e1e66ddaa2e319feb3021cd03ab083069493aba19e9a',
    'cron/scheduler_delivery.py': 'c71fb97b16e317537877ed7f7ba96d2f9164c6a793c65d57ba470862aca6c833',
    'gateway/platforms/base.py': 'efc0cde8e8ca628fc6c871906141075e7bd669529f2d4c0c6bf258187bbd27de',
    'gateway/run.py': '127109014ebf185ef99943ae10b363dcd179d99a84cde4f515ee040c94cd6e08',
    'gateway/run_busy.py': '376a7eddad4ba9b0039a27c9f4522cbb290f8a79a0b5f7949469c82997619be5',
    'gateway/run_inbound.py': '6fb0ebb2d9dbb13afbeb8d53c07a0b18eb678c0057f2614eb214946992702024',
    'gateway/run_notifications.py': '3bafa81564676e784235752b245dbadd2d994fa62189a3968684dd789ecb9533',
    'gateway/run_startup.py': '843bb2340ed552739f783a014fc75cf411ed93cba7ea5dcd87e8e87071d89d25',
    'gateway/run_turn.py': '80896c25948693f2fbb56777d03cbe97625462b34a464b4c3b33b16dc52d8b26',
    'gateway/run_turn_hygiene.py': 'b7dd2be1a37fbe8bd2a7b2a73d04c5c8c70f1e7b8527a3dc126464089a438bb9',
    'gateway/run_turn_persistence.py': '20e2e8b3fd0b6f57eba1d0e5c9c6e1c9da9d752d342dcd80c22667f146349116',
    'gateway/run_turn_prepare.py': '7e0e64ada314260159646428e16efce097db70d743cdc93d3f748d34a42a2025',
    'gateway/run_turn_runner.py': 'c1ba60ebb78c0738935ebcc73a1ed3979808ffe7bfd8065b1f8e6474578049e0',
}
EXPECTED_RENDERED_HASHES_104: dict[str, str] = {
    **EXPECTED_RENDERED_HASHES_103,
    'cron/scheduler_delivery.py': 'ac5a198aaa2f92b09ad022be5a89f7f5dfb3d74ec8849527500c89c83f64d281',
    'gateway/run.py': '0aca4c944f6a6ea13369fa490d5bbdcde05da5ccd3ccb4ca5c10c67ecb292e91',
    'gateway/run_background.py': '7641e2381d6fe8bae770ab293d13cb7e5b0e416ce299d493dd02f55b24344d1c',
    'gateway/run_inbound.py': '7be8de871b33a1f332476bc1e34745abcec930e0ac53496a2c530cbdb5929880',
    'gateway/run_startup.py': 'e313780ee4cfd6b417b55eebcf0afa6f2f21107b81ac53e97d2c1983b898b5d3',
    'gateway/run_turn_runner.py': 'd5282aae75c2a732b17356989b3830c00f7e052a3f342b1837d0d9ac04ea76f9',
}
EXPECTED_RENDERED_HASHES_108: dict[str, str] = {
    **EXPECTED_RENDERED_HASHES_104,
    "cron/scheduler.py": "6ca9a11ad6db104df99757f03c066e22095384ac90890ac7c47c5a34c2740030",
    "cron/scheduler_delivery.py": "dac7d5e1b66a576df7e30df6a1afd7fefb770ceeecb30a2f4ef07fece6123c76",
    "gateway/platforms/base.py": "93145691e2bc62beb1d3b103a0f59624fea39c242c2b0f80d8a5ccf56145813b",
    "gateway/run.py": "63addad55b15b1abbef3d09ec1382a795e6fe57844a1ebdd0c8792a55f94358f",
    "gateway/run_background.py": "d2ff137f51396b9630dd2a570274163f9ec9c8b90342077447b1b5c9f47deed0",
    "gateway/run_busy.py": "9d99ed663aac9c998d04cff0730064779e71ed48979d65ba95452c23ff96e49c",
    "gateway/run_inbound.py": "e8050a91b647c3f43db276dd889d92cab01d4802a35a885e058984e84185add4",
    "gateway/run_notifications.py": "e9f9d134e6b489cba8b03641afef0676add4ca6f95094d2febe895f65dbc7afb",
    "gateway/run_startup.py": "4b77cd51b38e2463c25f0aa5e8556b68ca4526520f2ae5377ff4785fcb06609f",
    "gateway/run_turn.py": "4748337b34edb599fa809abc97c8e988ab917ef828adc9f40d1e09e1d7187b10",
    "gateway/run_turn_hygiene.py": "2e8d4503dae080baa5e30a35020329d10e9207300f2fe44ac6d5f6bc99f2ecb3",
    "gateway/run_turn_persistence.py": "f7c4b0c34c11b06c3d000166bc4c9e1a584b1586f7c9b16f11f9f52f48caf3a0",
    "gateway/run_turn_prepare.py": "11fa0fdcfd250b74b86ff0666b4f1b9d28780e46e264ce838a69c9648434ec60",
    "gateway/run_turn_runner.py": "049fa9fbd93506cf927f62cf5ac8bcb6a145b50c2206e7dd90347cf21a7478a7",
}
EXPECTED_RENDERED_HASHES_110: dict[str, str] = {
    **EXPECTED_RENDERED_HASHES_108,
    "cron/scheduler.py": "2d4a5c53bd532d2f1b415ed061ee8afa1c38d16830c34792cfeea8e84171854d",
    "cron/scheduler_delivery.py": "812d726532f92b7e771548204e623f73fe2bdb604469230a62f6235817277e4f",
    "gateway/platforms/base.py": "a062541f423e4097f32f930fadb383eb7cd06d5d9a13a31874812d67bb2be4d0",
    "gateway/run.py": "e9ca1824b7f8450211f9aae3a1a6cf34b318a29c4772c515379f7519a40e6d00",
    "gateway/run_background.py": "d2ff137f51396b9630dd2a570274163f9ec9c8b90342077447b1b5c9f47deed0",
    "gateway/run_busy.py": "b02a5a858f2628b9c5f4437fa11140c5f5885eaa4f702f468b554db6c22f597e",
    "gateway/run_inbound.py": "1cf90d6f18fa0916a8554ba2d7d27209eb9b6e1a0f8ba1a824bc6f6b65e9ff69",
    "gateway/run_notifications.py": "e9f9d134e6b489cba8b03641afef0676add4ca6f95094d2febe895f65dbc7afb",
    "gateway/run_startup.py": "35d7b47cbd42c94f6538c2f4d3250301af8de609a03ad149e0b43cb58c5acbd7",
    "gateway/run_turn.py": "497a51e8554408cd680db3cf83c73473c1ae5dfb424fd6406b4321e112f21c3b",
    "gateway/run_turn_hygiene.py": "289bd0030c213cbd3519ed3f3789607e3c5df930cc877c2def37bb3c6b820ad1",
    "gateway/run_turn_persistence.py": "f7c4b0c34c11b06c3d000166bc4c9e1a584b1586f7c9b16f11f9f52f48caf3a0",
    "gateway/run_turn_prepare.py": "2a145c4909e75254c3fdf5451c502b9bed529c4098cb560644eeb2e5f81c17ab",
    "gateway/run_turn_runner.py": "39ce15acbcedc5f5cbc988ac2a79ff9e5350b2c07973730bf495f3864bb2f4f1",
}
EXPECTED_RENDERED_HASHES_102: dict[str, str] = {
    **EXPECTED_RENDERED_HASHES_103,
    'gateway/platforms/base.py': 'fe449efc2173bb8015c7436f9014d9f963c1dce584c4433751689f5c296559be',
    'gateway/run.py': '127c43dc60c96597be43ad519530b607a539ec15fb736d546cf0e3e94e392271',
    'gateway/run_background.py': '57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d',
    'gateway/run_busy.py': '8e358b629ebad1de1ffb0256ec90e6023387366433b47f97dbbf81dedc10fb62',
    'gateway/run_inbound.py': '9effa5f53189e0ff5d68605c682a59af314929dd03fa022576e07e1a032604a9',
    'gateway/run_notifications.py': '01b992e5ad95f586d293d7f2820f0177e10ec27f168b1a997a069645aa61029b',
    'gateway/run_startup.py': 'd126b5bf671a06f7e3d7a2e20190d9b578abbe86e6c4cf5e04d4698ba74f1f2a',
    'gateway/run_turn.py': 'ecb2aefd3c038d84a55347bf07e196d04c5fec28916c484964c9669ba1cf952a',
    'gateway/run_turn_hygiene.py': '249444b2657e46e7c742e21b190888d83092c24eb87654ef6c4e90e892ae7040',
    'gateway/run_turn_persistence.py': '2f62c4fe89052d8a38c10a7d98de7e8d56d8d9958dd055405d6e1c6aaedca382',
    'gateway/run_turn_prepare.py': '450750ba0a15233338bf8462d3a0a1de4b8d120c4918852c2f150424e3a7c04a',
    'gateway/run_turn_runner.py': '88fa16c5566b2e83178bee118e31aef56fca184c79163a286e86f32d66496857',
}
EXPECTED_RENDERED_HASHES_101: dict[str, str] = dict(EXPECTED_RENDERED_HASHES_102)

# v1.0.0 (2e0157dd930767521e3f9ed1a7f61a7b59a0576d) keeps the v0.23.6
# admission/settlement topology and Persistence owners while updating the
# exact Gateway/Persistence source bytes for the released semantic-version line.
EXPECTED_RENDERED_HASHES_111: dict[str, str] = {
    "gateway/platforms/base.py": "a062541f423e4097f32f930fadb383eb7cd06d5d9a13a31874812d67bb2be4d0",
    "gateway/run_turn_persistence.py": "f7c4b0c34c11b06c3d000166bc4c9e1a584b1586f7c9b16f11f9f52f48caf3a0",
    "gateway/run_turn.py": "497a51e8554408cd680db3cf83c73473c1ae5dfb424fd6406b4321e112f21c3b",
    "gateway/run.py": "e9ca1824b7f8450211f9aae3a1a6cf34b318a29c4772c515379f7519a40e6d00",
    "gateway/run_background.py": "d2ff137f51396b9630dd2a570274163f9ec9c8b90342077447b1b5c9f47deed0",
    "gateway/run_turn_prepare.py": "2a145c4909e75254c3fdf5451c502b9bed529c4098cb560644eeb2e5f81c17ab",
    "gateway/run_turn_hygiene.py": "289bd0030c213cbd3519ed3f3789607e3c5df930cc877c2def37bb3c6b820ad1",
    "gateway/run_turn_runner.py": "e0b19f926343ff915ae1c037e46efe7e15d412eb498f2625fac0cffda8ed6f23",
    "gateway/run_inbound.py": "1cf90d6f18fa0916a8554ba2d7d27209eb9b6e1a0f8ba1a824bc6f6b65e9ff69",
    "gateway/run_busy.py": "b02a5a858f2628b9c5f4437fa11140c5f5885eaa4f702f468b554db6c22f597e",
    "gateway/run_startup.py": "35d7b47cbd42c94f6538c2f4d3250301af8de609a03ad149e0b43cb58c5acbd7",
    "gateway/run_notifications.py": "e9f9d134e6b489cba8b03641afef0676add4ca6f95094d2febe895f65dbc7afb",
    "cron/scheduler.py": "2d4a5c53bd532d2f1b415ed061ee8afa1c38d16830c34792cfeea8e84171854d",
    "cron/scheduler_delivery.py": "812d726532f92b7e771548204e623f73fe2bdb604469230a62f6235817277e4f",
}

EXPECTED_RENDERED_HASHES_112: dict[str, str] = {
    "gateway/platforms/base.py": "a062541f423e4097f32f930fadb383eb7cd06d5d9a13a31874812d67bb2be4d0",
    "gateway/run_turn_persistence.py": "f7c4b0c34c11b06c3d000166bc4c9e1a584b1586f7c9b16f11f9f52f48caf3a0",
    "gateway/run_turn.py": "497a51e8554408cd680db3cf83c73473c1ae5dfb424fd6406b4321e112f21c3b",
    "gateway/run.py": "74e49ff9bd4f3a19e5ebb09af6e6d92ae00c914574299fa73e9b9a5af498a01d",
    "gateway/run_background.py": "d2ff137f51396b9630dd2a570274163f9ec9c8b90342077447b1b5c9f47deed0",
    "gateway/run_turn_prepare.py": "2a145c4909e75254c3fdf5451c502b9bed529c4098cb560644eeb2e5f81c17ab",
    "gateway/run_turn_hygiene.py": "4a0440672a80f37a3728119a991d80daa34054f9c6854cbf0653dcb56e30141c",
    "gateway/run_turn_runner.py": "ec8ec192d29062cbd1a1afdb5d68504207656e2cfe21b20b372c53f61b9bed66",
    "gateway/run_inbound.py": "0d16f1bdfa174c1e189908b9e1c009c976398b302ee5dd11df86bb516a9ab383",
    "gateway/run_busy.py": "b02a5a858f2628b9c5f4437fa11140c5f5885eaa4f702f468b554db6c22f597e",
    "gateway/run_startup.py": "a973ab2bfcea841d2f0d06c7e38362e987b1e4f5aefb52cae78198700d50d746",
    "gateway/run_notifications.py": "b7fa476eb1686d19545cebcf74b9fcff525a14fdfbefd3579c6b39640192e560",
    "cron/scheduler.py": "2d4a5c53bd532d2f1b415ed061ee8afa1c38d16830c34792cfeea8e84171854d",
    "cron/scheduler_delivery.py": "812d726532f92b7e771548204e623f73fe2bdb604469230a62f6235817277e4f",
}

SOURCE_HASHES_100 = {
    'gateway.platforms.base': '3332b367ea002477a6a99ffb6d29ba921f70d552466f1dd8d180b1c7df3676b5',
    'gateway.platforms.event': '438a4fbb8066a1d330eabddb0113ed22830c9fb9c262bacb6cec94a6a94ef929',
    'gateway.session_ingress': '3a1621e61a215c777ac1bf4a8d54247cd3417825948c29375e5bd13d7961febd',
    'gateway.session_authority': '4efde6bea171e482ddc47f9a4d7b0a25d9265e3158ff6fda0437427d80e3d568',
    'gateway.session_producer_lifecycle': '336b0cb4978129be591851e8524e53b948c6ffdffd66d9eb6fc4a1e0cec7cf56',
    'gateway.platforms.base_post_delivery': '7e1865ef9484c3ad863f214ad07491fd468958d15e7a4ba58d6f1752dcf897df',
    'gateway.run_turn_followup_ack': 'f45f7b93d091ecb57f30d80e18d08bca0aa7aae92a7bb796ae9ce4b499852283',
    'gateway.session_settlement_recovery': '318ac45609a1a963f80f4f1426001e5631fed4bf873d9f2e7053b05b78d0d5d5',
    'gateway.session_runtime_workers': '16db3f78cae20f5901f2e87e9c76e31311b78f28d653a33972d2878291ba2ba5',
    'gateway.session_results': '33d3987ad93c0ed7c71be37d91cb9a9edd1393324048c392b76b4a6c9db04a5e',
    'gateway.session_queued_controls': '1421784a60ae489b699e503ada70bbfc5d7450a6a079cb9b920ad249cc359b4c',
    'gateway.session_ingress_media': '27684d993c6f82ef3417201fc9a910265535067a8cfbbf9f4c7e678955ee2016',
    'gateway.session_retirement': '6fd39433411f2e5c481c7725e4a40cb8e251644d041f48616b0cdd6f2bb8a943',
    'gateway.session_contract': 'ed7281cf09315fdfca9bd9af0fd8ba3b212dfe0a4365e398f42c0406d755a168',
    'gateway.bot_loop_guard': '356fd5a990500fe8f409becaeb95e3152be952fddf9c533949ab57d3307bdc49',
    'gateway.bot_peer_notices': '671e75da3ff3c6fb8af43f9cfa4b4ec8c67f8e3fe605f6b4b7b888481897b9d6',
    'gateway.authz_mixin': '33293fb048bf3e93943bb4cbcfa7150c9c85dd86d6f4dc27ea189e6b40d7c685',
    'gateway.run_turn_persistence': 'f00433aa301bcbd339caddaac41fdf38b2f425dab42625283f1617e235f75a11',
    'gateway.run_turn': 'd698e48391059920cb599042853f5bdb0255a37d74e1950fb7364543ace48b41',
    'gateway.run': '825c53326609888e3ab82839f9b5e86853e7d0be75dcdba6dac0572ee65502d1',
    'gateway.run_background': '57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d',
    'gateway.run_turn_prepare': '5fa11c7dddf007a9efcc6302c08be51a6842a7f1cee935d9aa0b3aa523bb26f7',
    'gateway.run_turn_hygiene': '249444b2657e46e7c742e21b190888d83092c24eb87654ef6c4e90e892ae7040',
    'gateway.run_turn_progress': '543085ccf5ef2c677c1af626cbb4bb66d576d3df3122f986f7f7897af20e5a9b',
    'gateway.run_turn_runner': 'f75927e9dd27978c7d7e25a807a80405f4d689449ee284aedd0b0b2264210bf7',
    'gateway.run_inbound': '7c700efd7c779bcdced0174277de8544dad5d798b3c941c2da9e693dc9c2407f',
    'gateway.run_busy': '7215e7ff1019035ca7aa40c32b68a3ace012bb9e13f580b76aee8aa5940a549c',
    'gateway.run_startup': 'a9ea477c38fcba676667527633035164e5e70927a304af62f0e167972100374e',
    'gateway.run_notifications': 'b63ed426d14f80adb9ae4c8894f7ea52c251e41e3e176b85ed5ca32af8525fdd',
    'cron.scheduler': '50c996b71711af574f8281e305f2b48f0e2ccb020d4258a8df9d63587d0b60fc',
    'cron.scheduler_delivery': '99b75912edf84ac9dfdf08d352dec3a2736ef9c29d7faa759efa1f2cefd8c7eb',
    'agent.runtime_scope': 'be0628c2ce77d79301b0225a9b79f1270f756e7ac7421a41dec9ad7cb7d9c80c',
    'gateway.platforms.base_delivery_ledger': '8c8aefe86a6ec3bc05f77136f26bfb2b3d6f82cf7d533777e9ea5da26e6bdee0',
    'gateway.platforms.base_session_command': 'd59c102b32fc1d3bdca74487496f96e7af6b52ff6ec05e4652aff714115bff33',
    'gateway.session_persistence': 'f2b90d44a8d361874f9c22a0ca5c9af8d9e89e96f64c282f88758bf1a7485c46',
    'persistence_assembly': '94cddc7bc09e1d56d460b42301d40185bb0c4282820feee277e55791e8590c05',
    'persistence.core.context': '45b4c51124f4af2482cf36aa24e432b4de07dc4e10480ea71f187206a450d183',
    'persistence.authority.admissions': '0020cb9ee7a0dce57a089652b9bd1fdb33eddf7cf9f312434082f3df6d53a11b',
    'persistence.authority.runtime': '1b0789ff73c3f32a8548af5a94191a466d02fdd2b9d6d84893edf6a3696fd1a3',
    'persistence.sqlite._backend': '1377178c2ababc2042c5b87bcec463f4e451715de121100c2c8dfcbd747b98fd',
    'persistence.sqlite.authority.admissions': 'a7093752ad760a22c5951504040a6280033536a6a2ce0ef15aa89b584031f113',
    'persistence.sqlite.authority.runtime': 'b1e49ed81575da2e132fc182f72ceb734702f29f5a3065eccc9e678dc33fe879',
    'persistence.sqlite.authority._admission_store': '20a332b90a96a5615fa47b891d43a4458d82df318ee332dfa5b38be4fd352934',
    'persistence.sqlite.authority._runtime': '507eca4e0167bd20337cb370bc4d273ab881dd26a876dbb40399d28b468c37be',
    'persistence.sqlite.authority._runtime_ends': '4fa895709a3a8fd5b63e601b15443c78cfc40e9716f78526f4e5151dc494cae0',
    'persistence.authority.vocabulary': 'd744840c65b955cb117182a5abbc57bbe8e6211dd75aae40aadf27ad07fea328',
    'gateway.session_automation': 'bdd155d44c9f7d71ce10d81b06256075cd833b83b81438c4694517622f75f5cf',
    'gateway.session_envelope': 'f60a08b4073a9718f577c4f6b782f90b5ee5fc9c4635a060b80f80ef4527599d',
}
CORE_HASHES_100 = {name: SOURCE_HASHES_100[name] for name in (
    "gateway.session_ingress", "gateway.session_authority")}
EXPECTED_RENDERED_HASHES_100 = {
    **EXPECTED_RENDERED_HASHES_0236,
    'cron/scheduler.py': '50c996b71711af574f8281e305f2b48f0e2ccb020d4258a8df9d63587d0b60fc',
    'cron/scheduler_delivery.py': 'e22b67994d5ac07c04614ebf283f4f205b28d99dab617533708cda66f713e675',
    'gateway/platforms/base.py': '2f2aac9f36eb291bdb930ffe42f3bda7bba88d51b262d5fa5c764d71862ea721',
    'gateway/run.py': '825c53326609888e3ab82839f9b5e86853e7d0be75dcdba6dac0572ee65502d1',
    'gateway/run_busy.py': '6d074883ea474ef44368b5958ea77c6aa021fc85870b1ad593a952272dd718e3',
    'gateway/run_inbound.py': '0ae02311ba0c0e56a7be1cfc0b54888a82a27a2b430c4a1e39b1917dbb780ca0',
    'gateway/run_notifications.py': '01b992e5ad95f586d293d7f2820f0177e10ec27f168b1a997a069645aa61029b',
    'gateway/run_startup.py': 'd126b5bf671a06f7e3d7a2e20190d9b578abbe86e6c4cf5e04d4698ba74f1f2a',
    'gateway/run_turn.py': '32833c0b32f61d1ddc0f65629d1c56cfc061e281a00006d67b49b447488618b1',
    'gateway/run_turn_hygiene.py': '249444b2657e46e7c742e21b190888d83092c24eb87654ef6c4e90e892ae7040',
    'gateway/run_turn_prepare.py': '5fa11c7dddf007a9efcc6302c08be51a6842a7f1cee935d9aa0b3aa523bb26f7',
    'gateway/run_turn_runner.py': 'c900c4c11f2d11dec8fc3a6335b50a63bc137a9427e029544c73faf102eb8a5e',
}

TOPOLOGY_HASHES = (SOURCE_HASHES, SOURCE_HASHES_0227, SOURCE_HASHES_0230,
                   SOURCE_HASHES_0231, SOURCE_HASHES_0232, SOURCE_HASHES_0233,
                   SOURCE_HASHES_0234, SOURCE_HASHES_0235, SOURCE_HASHES_0236,
                   SOURCE_HASHES_100,
                   SOURCE_HASHES_103, SOURCE_HASHES_104, SOURCE_HASHES_108, SOURCE_HASHES_110, SOURCE_HASHES_111, SOURCE_HASHES_112,
                   SOURCE_HASHES_101, SOURCE_HASHES_102)
_FUNCTIONS = {
    "gateway.platforms.base": ("_split_post_delivery_entry",
                               "BasePlatformAdapter.send_typing", "BasePlatformAdapter.on_processing_start"),
    "gateway.session_ingress": (
        "_admission_scope", "_execution_scope", "_launch_body_if_launch_owner",
        "_take_post_delivery", "_hand_back_post_delivery", "fire_post_delivery", "_registry"),
    "gateway.session_authority": ("SessionAuthority._admitted", "SessionAuthority._settle_cancelled"),
    "gateway.session_producer_lifecycle": (
        "_turns", "mark_producer_admission", "_open", "_executed_outcome",
        "producer_turn", "close_producer_turn", "drop_producer_turn",
        "_Bracket.__init__", "_Bracket.stop_typing", "_Bracket.close"),
    "gateway.platforms.base_post_delivery": ("run_post_delivery_callback",),
    "gateway.run_turn_followup_ack": ("_followup_processing_hooks_apply",),
}
_DECORATED = {("gateway.session_ingress", "_admission_scope"),
              ("gateway.session_producer_lifecycle", "producer_turn")}
# v0.23.0 adds the exact settlement/delivery and bot-loop closure. Each loaded
# function is checked against its complete pinned source, not only its name.
_FUNCTIONS_0230 = {
    **_FUNCTIONS,
    "gateway.platforms.event": (),
    "gateway.session_settlement_recovery": (
        "_mark_unknown", "_transfers", "recover_failed_settlement",
        "completion_payload", "_publish_completion", "owner_stop_notice",
        "gateway_refusal_boundary", "_release_media", "commit_and_publish",
        "settle_with_retry", "publish_terminal", "settle_and_deliver",
        "hand_collection_to_drain", "release_media_after_delivery",
        "_collect_queued_media",
    ),
    "gateway.session_runtime_workers": (
        "executing_sessions", "uncounted_runtime_work", "persist_work_count",
        "mutation_tasks", "track_mutation", "tracked_write", "start_turn_worker",
        "track_turn_worker", "physical_workers", "stop_authority_work",
        "join_authority_work",
    ),
    "gateway.session_results": (
        "retain_result", "prepare_result", "finish_result", "admission_result",
        "close_discarded_turn",
    ),
    "gateway.session_queued_controls": ("steer_transfers", "publish_transfers"),
    "gateway.session_ingress_media": (
        "capture_lease", "drop_capture_lease", "release_admission_media",
        "sweep_settled_media", "restore_native_media",
    ),
    "gateway.session_retirement": ("restore_retired", "touch_restored"),
    "gateway.session_contract": (),
    "gateway.bot_loop_guard": (
        "configured_bot_user", "BotLoopGuard.chain_admit",
        "BotLoopGuard.note_reply",
    ),
    "gateway.bot_peer_notices": ("automatic_notices_allowed",),
    "gateway.authz_mixin": (
        "GatewayAuthorizationMixin._admit_bot_chain",
        "GatewayAuthorizationMixin._note_bot_reply",
    ),
    "gateway.run_turn_persistence": (
        "GatewayTurnPersistenceMixin._deliver_turn_response_then_limit_offer",
        "GatewayTurnPersistenceMixin._hmwa_deliver_turn_response",
    ),
    "gateway.run_turn": ("GatewayTurnMixin._handle_message_with_agent",),
    "hermes_state_runtime": (
        "_epoch", "_admission", "get_session_admission", "claim_session_input",
        "settle_session_input", "cancel_session_input",
        "settle_steer_transfers", "resolve_unknown_session_input",
    ),
    "gateway.run": (),
    "gateway.run_background": (),
    "gateway.run_turn_prepare": (),
    "gateway.run_turn_hygiene": (),
    "gateway.run_turn_runner": (),
    "gateway.run_inbound": (),
    "gateway.run_busy": (),
    "gateway.run_startup": (),
    "gateway.run_notifications": (),
    "cron.scheduler": (),
    "cron.scheduler_delivery": (),
}
FUNCTIONS_0230 = _FUNCTIONS_0230
DECORATED_0230 = _DECORATED
# Only this pinned helper uses the synchronous contextlib wrapper. Never unwrap
# arbitrary __wrapped__ chains, or treat every generator as a context manager.
SYNC_DECORATED_0230 = frozenset({
    ("gateway.session_ingress_media", "capture_lease"),
})
FUNCTIONS_0231 = FUNCTIONS_0230
DECORATED_0231 = DECORATED_0230
SYNC_DECORATED_0231 = SYNC_DECORATED_0230
# These modules are imported lazily by the pinned settlement path. Their source
# bytes are always checked; loaded bindings are checked as soon as they exist.
OPTIONAL_MODULES_0230 = frozenset({
    "gateway.session_settlement_recovery",
    "gateway.session_runtime_workers",
    "gateway.session_results",
    "gateway.session_queued_controls",
    "gateway.session_ingress_media",
    "gateway.session_retirement",
    "gateway.session_contract",
    "gateway.bot_loop_guard",
    "gateway.bot_peer_notices",
    "gateway.authz_mixin",
    "gateway.run_turn_persistence",
    "gateway.run_turn",
    "hermes_state_runtime",
    "gateway.run",
    "gateway.run_background",
    "gateway.run_turn_prepare",
    "gateway.run_turn_hygiene",
    "gateway.run_turn_runner",
    "gateway.run_inbound",
    "gateway.run_busy",
    "gateway.run_startup",
    "gateway.run_notifications",
    "cron.scheduler",
    "cron.scheduler_delivery",
})
OPTIONAL_MODULES_0231 = OPTIONAL_MODULES_0230
FUNCTIONS_0232 = {
    **FUNCTIONS_0231,
    "agent.runtime_scope": ("bind_turn", "claim_fence"),
    "gateway.platforms.base_delivery_ledger": (
        "ledger_bracket", "record_final_obligation", "finalize_final_obligation",
    ),
    "gateway.platforms.base_session_command": ("dispatch_active_session_command",),
}
DECORATED_0232 = DECORATED_0231
SYNC_DECORATED_0232 = SYNC_DECORATED_0231 | {("agent.runtime_scope", "bind_turn")}
OPTIONAL_MODULES_0232 = OPTIONAL_MODULES_0231 | frozenset({
    "agent.runtime_scope",
    "gateway.platforms.base_delivery_ledger",
    "gateway.platforms.base_session_command",
})
FUNCTIONS_0233 = {
    **{k: v for k, v in FUNCTIONS_0232.items() if k != "hermes_state_runtime"},
    "gateway.session_results": ("retain_result", "prepare_result", "finish_result"),
    "gateway.session_authority": (*FUNCTIONS_0232["gateway.session_authority"], "admission_row"),
    "gateway.session_persistence": ("authority_persistence",),
    "persistence_assembly": (
        "Persistence.__getattr__",
        "Persistence._bound_store",
        "Persistence.serves_same_store",
        "Persistence.close",
    ),
    "persistence.core.context": ("ProfileScope.__post_init__",),
    "persistence.authority.admissions": (),
    "persistence.authority.runtime": (),
    "persistence.sqlite._backend": (
        "SQLiteStore.holder",
        "SQLiteStore.serves_same_store",
        "SQLiteBackend._holder",
    ),
    "persistence.sqlite.authority.admissions": ("SQLiteAdmissionRepository.get", "_record"),
    "persistence.sqlite.authority.runtime": ("SQLiteSessionRuntimeRepository.current_epoch",),
    "persistence.sqlite.authority._admission_store": ("get_session_admission",),
    "persistence.sqlite.authority._runtime": ("_row", "refused"),
    "persistence.sqlite.authority._runtime_ends": ("current_epoch",),
}
DECORATED_0233 = DECORATED_0232
SYNC_DECORATED_0233 = SYNC_DECORATED_0232 | {("persistence.sqlite.authority._runtime", "refused")}
OPTIONAL_MODULES_0233 = (OPTIONAL_MODULES_0232 - frozenset({"hermes_state_runtime"})) | frozenset({
    "persistence_assembly",
    "persistence.core.context",
    "persistence.authority.admissions",
    "persistence.authority.runtime",
    "persistence.sqlite._backend",
    "persistence.sqlite.authority.admissions",
    "persistence.sqlite.authority.runtime",
    "persistence.sqlite.authority._admission_store",
    "persistence.sqlite.authority._runtime",
    "persistence.sqlite.authority._runtime_ends",
})
FUNCTIONS_0234 = {
    **FUNCTIONS_0233,
    "persistence.authority.vocabulary": ("retry_input",),
}
DECORATED_0234 = DECORATED_0233
SYNC_DECORATED_0234 = SYNC_DECORATED_0233
OPTIONAL_MODULES_0234 = OPTIONAL_MODULES_0233 | frozenset({
    "persistence.authority.vocabulary",
})
FUNCTIONS_0235 = {
    **FUNCTIONS_0234,
    "gateway.session_authority": (
        *FUNCTIONS_0234["gateway.session_authority"], "SessionAuthority.admit_automation",
    ),
    "gateway.session_automation": (
        "admit_automation", "admit_route_wake", "restore_local_automation",
        "restore_origin", "_identity_origin",
    ),
    "gateway.session_envelope": ("restore_native", "restore_native_source", "check_native_route"),
}
DECORATED_0235 = DECORATED_0234
SYNC_DECORATED_0235 = SYNC_DECORATED_0234
OPTIONAL_MODULES_0235 = OPTIONAL_MODULES_0234 | frozenset({
    "gateway.session_automation", "gateway.session_envelope",
})
FUNCTIONS_0236 = FUNCTIONS_0235
DECORATED_0236 = DECORATED_0235
SYNC_DECORATED_0236 = SYNC_DECORATED_0235
OPTIONAL_MODULES_0236 = OPTIONAL_MODULES_0235
FUNCTIONS_103 = FUNCTIONS_0236
DECORATED_103 = DECORATED_0236
SYNC_DECORATED_103 = SYNC_DECORATED_0236
OPTIONAL_MODULES_103 = OPTIONAL_MODULES_0236
FUNCTIONS_104 = FUNCTIONS_103
DECORATED_104 = DECORATED_103
SYNC_DECORATED_104 = SYNC_DECORATED_103
OPTIONAL_MODULES_104 = OPTIONAL_MODULES_103
FUNCTIONS_108 = {
    **FUNCTIONS_104,
    "gateway.session_ingress": (
        *FUNCTIONS_104["gateway.session_ingress"], "_execute_claimed",
    ),
    "gateway.session_authority": (
        *FUNCTIONS_104["gateway.session_authority"],
        "SessionAuthority._drain", "SessionAuthority._run_claimed",
    ),
    "gateway.session_settlement_recovery": (
        *FUNCTIONS_104["gateway.session_settlement_recovery"],
        "run_claimed_admission",
    ),
}
DECORATED_108 = DECORATED_104
SYNC_DECORATED_108 = SYNC_DECORATED_104
OPTIONAL_MODULES_108 = OPTIONAL_MODULES_104
FUNCTIONS_110 = FUNCTIONS_108
DECORATED_110 = DECORATED_108
SYNC_DECORATED_110 = SYNC_DECORATED_108
OPTIONAL_MODULES_110 = OPTIONAL_MODULES_108
FUNCTIONS_111 = FUNCTIONS_110
DECORATED_111 = DECORATED_110
SYNC_DECORATED_111 = SYNC_DECORATED_110
OPTIONAL_MODULES_111 = OPTIONAL_MODULES_110
FUNCTIONS_112 = FUNCTIONS_111
DECORATED_112 = DECORATED_111
SYNC_DECORATED_112 = SYNC_DECORATED_111
OPTIONAL_MODULES_112 = OPTIONAL_MODULES_111
FUNCTIONS_102 = {
    **FUNCTIONS_103,
    "gateway.run_turn_runner_approval_transport": ("approval_transport",),
    "gateway.profile_scope_prefetch": (
        "prefetched_delivery_scopes", "prefetched_profile_scopes",
    ),
}
DECORATED_102 = DECORATED_103 | {
    ("gateway.profile_scope_prefetch", "prefetched_profile_scopes"),
}
SYNC_DECORATED_102 = SYNC_DECORATED_103
OPTIONAL_MODULES_102 = OPTIONAL_MODULES_103 | frozenset({
    "gateway.run_turn_runner_approval_transport",
    "gateway.profile_scope_prefetch",
})
FUNCTIONS_101 = FUNCTIONS_102
DECORATED_101 = DECORATED_102
SYNC_DECORATED_101 = SYNC_DECORATED_102
OPTIONAL_MODULES_101 = OPTIONAL_MODULES_102
FUNCTIONS_100 = {**FUNCTIONS_0236, "gateway.run_turn_progress": ()}
DECORATED_100 = DECORATED_0236
SYNC_DECORATED_100 = SYNC_DECORATED_0236
OPTIONAL_MODULES_100 = OPTIONAL_MODULES_0236 | frozenset({"gateway.run_turn_progress"})


_MISSING_DEFAULT = object()
_COMPILE_CACHE_LIMIT = 32
_COMPILE_CACHE: OrderedDict[tuple[str, str], CodeType] = OrderedDict()
_COMPILE_CACHE_LOCK = threading.Lock()
_FUNCTION_NODE_CACHE_LIMIT = 256
_FUNCTION_NODE_CACHE: OrderedDict[tuple[str, str], object] = OrderedDict()
_FUNCTION_NODE_CACHE_LOCK = threading.Lock()
_AST_TREE_CACHE_LIMIT = 64
_AST_TREE_CACHE: OrderedDict[str, ast.Module] = OrderedDict()
_AST_TREE_CACHE_LOCK = threading.Lock()
_OWNED_REMOVAL_CACHE_LIMIT = 32
_OWNED_REMOVAL_CACHE: OrderedDict[tuple[str, ...], bytes] = OrderedDict()
_OWNED_REMOVAL_CACHE_LOCK = threading.Lock()


def _module_path(name: str) -> str:
    return name.replace(".", "/") + ".py"


def _compiled_source(code_raw: bytes, path: Path) -> CodeType:
    key = (sha256(code_raw).hexdigest(), str(path))
    with _COMPILE_CACHE_LOCK:
        cached = _COMPILE_CACHE.get(key)
        if cached is not None:
            _COMPILE_CACHE.move_to_end(key)
            return cached
    compiled = compile(code_raw, str(path), "exec", dont_inherit=True)
    with _COMPILE_CACHE_LOCK:
        _COMPILE_CACHE[key] = compiled
        while len(_COMPILE_CACHE) > _COMPILE_CACHE_LIMIT:
            _COMPILE_CACHE.popitem(last=False)
    return compiled


def _parsed_ast(source: bytes | str) -> ast.Module:
    """Private read-only AST cache; callers must never mutate or expose it."""
    text = source.decode("utf-8") if isinstance(source, bytes) else source
    key = sha256(text.encode("utf-8")).hexdigest()
    with _AST_TREE_CACHE_LOCK:
        cached = _AST_TREE_CACHE.get(key)
        if cached is not None:
            _AST_TREE_CACHE.move_to_end(key)
            return cached
    tree = ast.parse(text)
    with _AST_TREE_CACHE_LOCK:
        _AST_TREE_CACHE[key] = tree
        while len(_AST_TREE_CACHE) > _AST_TREE_CACHE_LIMIT:
            _AST_TREE_CACHE.popitem(last=False)
    return tree


def _owned_removal_key(
    target: str, raw: bytes, peer_sources: dict[str, str] | None,
) -> tuple[str, ...]:
    peers = tuple(
        f"{name}:{sha256(text.encode('utf-8')).hexdigest()}"
        for name, text in sorted((peer_sources or {}).items())
    )
    return (target, sha256(raw).hexdigest(), *peers)


def _cached_owned_removal(key: tuple[str, ...]) -> bytes | None:
    """Reuse a pure normalization result; never cache disk or loaded facts."""
    with _OWNED_REMOVAL_CACHE_LOCK:
        cached = _OWNED_REMOVAL_CACHE.get(key)
        if cached is not None:
            _OWNED_REMOVAL_CACHE.move_to_end(key)
            return cached
    return None


def _remember_owned_removal(key: tuple[str, ...], original: bytes) -> None:
    with _OWNED_REMOVAL_CACHE_LOCK:
        _OWNED_REMOVAL_CACHE[key] = original
        while len(_OWNED_REMOVAL_CACHE) > _OWNED_REMOVAL_CACHE_LIMIT:
            _OWNED_REMOVAL_CACHE.popitem(last=False)


def _read_023_set_sources(
    root: Path,
    source_hashes: dict[str, str],
    expected_rendered: tuple[dict[str, str], ...],
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    """Verify clean or strictly owned rendered sources, and return both forms.

    Installed v0.23.0+ Gateway files carry HFC-owned hook blocks. Their exact
    owner removal must reproduce the pinned clean bytes, while their expected
    rendered bytes are the only source that can describe loaded function code.
    Every whole-file set is matched exactly; mixed or foreign bytes fail.
    """
    from .install import decomposed_ownership
    from .install.source_layout import DECOMPOSED_SOURCE_TARGETS

    originals: dict[str, bytes] = {}
    installed: dict[str, bytes] = {}
    owned = {
        name: _module_path(name)
        for name in source_hashes
        if _module_path(name) in DECOMPOSED_SOURCE_TARGETS
    }
    try:
        for name, digest in source_hashes.items():
            path = root / _module_path(name)
            before = path.lstat()
            limit = (
                1024 * 1024
                if _module_path(name) in DECOMPOSED_SOURCE_TARGETS
                else 256 * 1024
            )
            if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
                return None
            raw = path.read_bytes()
            after = path.lstat()
            if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                    != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
                return None
            key = None
            if name in owned:
                peer_sources = None
                if name == "gateway.platforms.base" and source_hashes in (
                    SOURCE_HASHES_0232, SOURCE_HASHES_0233, SOURCE_HASHES_0234,
                    SOURCE_HASHES_0235, SOURCE_HASHES_0236, SOURCE_HASHES_100, SOURCE_HASHES_103,
                    SOURCE_HASHES_104, SOURCE_HASHES_108, SOURCE_HASHES_110, SOURCE_HASHES_111, SOURCE_HASHES_112,
                    SOURCE_HASHES_102,
                    SOURCE_HASHES_101,
                ):
                    from .install.source_layout import read_peer_contract_sources
                    peer_sources = read_peer_contract_sources(root)
                key = _owned_removal_key(owned[name], raw, peer_sources)
                original = _cached_owned_removal(key)
                if original is None:
                    if peer_sources is None:
                        original = decomposed_ownership._remove_target(owned[name], raw)
                    else:
                        original = decomposed_ownership._remove_target(
                            owned[name], raw, peer_sources=peer_sources,
                        )
            else:
                original = raw
            if original is None or sha256(original).hexdigest() != digest:
                return None
            if key is not None:
                _remember_owned_removal(key, original)
            originals[name] = original
            installed[name] = raw
        if any(installed[name] != originals[name] for name in source_hashes
               if name not in owned):
            return None
        if all(installed[name] == originals[name] for name in owned):
            return originals, originals
        # Clean sources returned above. Installed hooks must match one exact
        # published whole-file set for the pinned stable; mixed or foreign
        # bytes match neither set.
        if _HFC_VERSION != RENDER_VERSION_0230:
            return None
        if not any(
            set(owned.values()) == set(expected)
            and all(
                sha256(installed[name]).hexdigest() == expected[owned[name]]
                for name in owned
            )
            for expected in expected_rendered
        ):
            return None
        code_source = {
            name: (installed[name] if name in owned
                   else originals[name])
            for name in source_hashes
        }
        return originals, code_source
    except (OSError, UnicodeError, ValueError, SyntaxError, TypeError):
        return None


def source_bytes_0230(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_0230,
        (EXPECTED_RENDERED_HASHES_0230, LEGACY_EXPECTED_RENDERED_HASHES_0230),
    )


def source_bytes_0231(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_0231, (EXPECTED_RENDERED_HASHES_0231,),
    )


def source_bytes_0232(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_0232, (EXPECTED_RENDERED_HASHES_0232,),
    )


def source_bytes_0233(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_0233, (EXPECTED_RENDERED_HASHES_0233,),
    )


def source_bytes_0234(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_0234, (EXPECTED_RENDERED_HASHES_0234,),
    )


def source_bytes_0235(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_0235, (EXPECTED_RENDERED_HASHES_0235,),
    )


def source_bytes_0236(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_0236, (EXPECTED_RENDERED_HASHES_0236,),
    )


def source_bytes_103(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_103, (EXPECTED_RENDERED_HASHES_103,),
    )


def source_bytes_104(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_104, (EXPECTED_RENDERED_HASHES_104,),
    )


def source_bytes_108(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_108, (EXPECTED_RENDERED_HASHES_108,),
    )


def source_bytes_110(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_110, (EXPECTED_RENDERED_HASHES_110,),
    )


def source_bytes_111(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_111, (EXPECTED_RENDERED_HASHES_111,),
    )


def source_bytes_112(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_112, (EXPECTED_RENDERED_HASHES_112,),
    )


def source_bytes_102(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_102, (EXPECTED_RENDERED_HASHES_102,),
    )


def source_bytes_101(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_101, (EXPECTED_RENDERED_HASHES_101,),
    )


def _is_overload_stub(node: ast.AST) -> bool:
    for decorator in getattr(node, "decorator_list", ()):
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if getattr(target, "id", None) == "overload" or getattr(target, "attr", None) == "overload":
            return True
    return False


def source_bytes_100(
    root: Path,
) -> tuple[dict[str, bytes], dict[str, bytes]] | None:
    return _read_023_set_sources(
        root, SOURCE_HASHES_100, (EXPECTED_RENDERED_HASHES_100,),
    )


def _function_node(source: bytes | str, qualified: str) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    text = source.decode("utf-8") if isinstance(source, bytes) else source
    key = (sha256(text.encode("utf-8")).hexdigest(), qualified)
    with _FUNCTION_NODE_CACHE_LOCK:
        cached = _FUNCTION_NODE_CACHE.get(key)
        if cached is not None:
            _FUNCTION_NODE_CACHE.move_to_end(key)
            return cached  # type: ignore[return-value]
        if key in _FUNCTION_NODE_CACHE:
            return None
    tree = _parsed_ast(text)
    owner, _, name = qualified.rpartition(".")
    scopes = (
        [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == owner]
        if owner else [tree]
    )
    if len(scopes) != 1:
        return None
    nodes = [
        n for n in ast.walk(scopes[0])
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name
    ]
    if len(nodes) != 1:
        # ``@overload`` stubs precede the one concrete implementation.
        nodes = [n for n in nodes if not _is_overload_stub(n)]
    node = nodes[0] if len(nodes) == 1 else None
    with _FUNCTION_NODE_CACHE_LOCK:
        _FUNCTION_NODE_CACHE[key] = node
        while len(_FUNCTION_NODE_CACHE) > _FUNCTION_NODE_CACHE_LIMIT:
            _FUNCTION_NODE_CACHE.popitem(last=False)
    return node


def _default_value(
    node: ast.AST, namespace: dict[str, Any], filename: str
) -> object:
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        pass
    scope = dict(namespace)
    scope.setdefault("__builtins__", builtins.__dict__)
    try:
        expression = ast.Expression(body=cast(ast.expr, node))
        return eval(compile(expression, filename, "eval"), scope)
    except Exception:
        return _MISSING_DEFAULT


def _expected_function_defaults(
    source: bytes | str, qualified: str,
    namespace: dict[str, Any], filename: str
) -> tuple[tuple[object, ...], dict[str, object]] | None:
    node = _function_node(source, qualified)
    if node is None:
        return None
    defaults = tuple(
        _default_value(value, namespace, filename) for value in node.args.defaults
    )
    kwdefaults = {
        arg.arg: _default_value(value, namespace, filename)
        for arg, value in zip(node.args.kwonlyargs, node.args.kw_defaults)
        if value is not None
    }
    if _MISSING_DEFAULT in defaults or any(
        value is _MISSING_DEFAULT for value in kwdefaults.values()
    ):
        return None
    return defaults, kwdefaults


def _same_default(actual: object, expected: object) -> bool:
    if actual is expected:
        return True
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (bool, int, float, str, bytes, type(None))):
        return actual == expected
    if isinstance(expected, tuple):
        return isinstance(actual, tuple) and len(actual) == len(expected) and all(
            _same_default(left, right) for left, right in zip(actual, expected)
        )
    return False


def _defaults_match(
    function: object,
    expected: tuple[tuple[object, ...], dict[str, object]],
) -> bool:
    expected_defaults, expected_kwdefaults = expected
    actual_defaults = getattr(function, "__defaults__", None) or ()
    actual_kwdefaults = getattr(function, "__kwdefaults__", None) or {}
    return (
        len(actual_defaults) == len(expected_defaults)
        and all(_same_default(left, right)
                for left, right in zip(actual_defaults, expected_defaults))
        and set(actual_kwdefaults) == set(expected_kwdefaults)
        and all(_same_default(actual_kwdefaults[key], expected_kwdefaults[key])
                for key in expected_kwdefaults)
    )


def source_bytes(
    root: Path, expected: dict[str, str] | None = None
) -> dict[str, bytes] | None:
    if expected == SOURCE_HASHES_0230:
        pair = source_bytes_0230(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_0231:
        pair = source_bytes_0231(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_0232:
        pair = source_bytes_0232(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_0233:
        pair = source_bytes_0233(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_0234:
        pair = source_bytes_0234(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_0235:
        pair = source_bytes_0235(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_0236:
        pair = source_bytes_0236(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_103:
        pair = source_bytes_103(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_104:
        pair = source_bytes_104(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_108:
        pair = source_bytes_108(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_110:
        pair = source_bytes_110(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_111:
        pair = source_bytes_111(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_112:
        pair = source_bytes_112(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_101:
        pair = source_bytes_101(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_102:
        pair = source_bytes_102(root)
        return None if pair is None else pair[0]
    if expected == SOURCE_HASHES_100:
        pair = source_bytes_100(root)
        return None if pair is None else pair[0]
    try:
        result = {}
        for name, digest in (expected or SOURCE_HASHES).items():
            path = root / (name.replace(".", "/") + ".py")
            before = path.lstat()
            limit = 1024 * 1024 if name == "gateway.platforms.base" else 256 * 1024
            if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
                return None
            raw = path.read_bytes()
            after = path.lstat()
            if name == "gateway.platforms.base":
                from .install.patcher import remove_base_patch
                raw = remove_base_patch(raw.decode("utf-8")).encode("utf-8")
            if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                    != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
                    or sha256(raw).hexdigest() != digest):
                return None
            result[name] = raw
        return result
    except (OSError, UnicodeError, ValueError, SyntaxError):
        return None


def _verified_contextmanager(function: object, *, synchronous: bool) -> object | None:
    """Return only the single generator held by an exact contextlib wrapper."""
    if not inspect.isfunction(function):
        return None
    wrapped: object | None = getattr(function, "__wrapped__", None)
    expected_wrapper: Any
    if synchronous:
        if not inspect.isgeneratorfunction(wrapped):
            return None
        expected_wrapper = contextmanager(wrapped)
    else:
        if not inspect.isasyncgenfunction(wrapped):
            return None
        expected_wrapper = asynccontextmanager(wrapped)
    # An `is not` against the Any-typed cell_contents would re-narrow
    # `wrapped` to Any; compare through a typed alias to keep its declared
    # object|None type for the final return.
    wrapped_cell: object | None = wrapped
    if (function.__code__ is not expected_wrapper.__code__
            or function.__globals__ is not expected_wrapper.__globals__
            or function.__defaults__ is not expected_wrapper.__defaults__
            or function.__kwdefaults__ is not expected_wrapper.__kwdefaults__
            or function.__closure__ is None
            or len(function.__closure__) != 1
            or function.__closure__[0].cell_contents is not wrapped_cell):
        return None
    return wrapped


def verified(
    root: Path, ingress: ModuleType, authority: ModuleType,
    expected: dict[str, str] | None = None,
    functions: dict[str, tuple[str, ...]] | None = None,
    decorated: set[tuple[str, str]] | None = None,
    optional_modules: frozenset[str] = frozenset(),
) -> bool:
    """Bind loaded helpers and their explicitly registered contextlib wrappers."""
    from .admission_completion import _claim_frame, _compiled_code, _shape

    if expected == SOURCE_HASHES_0230:
        pair = source_bytes_0230(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_0231:
        pair = source_bytes_0231(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_0232:
        pair = source_bytes_0232(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_0233:
        pair = source_bytes_0233(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_0234:
        pair = source_bytes_0234(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_0235:
        pair = source_bytes_0235(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_0236:
        pair = source_bytes_0236(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_103:
        pair = source_bytes_103(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_104:
        pair = source_bytes_104(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_108:
        pair = source_bytes_108(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_110:
        pair = source_bytes_110(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_111:
        pair = source_bytes_111(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_112:
        pair = source_bytes_112(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_101:
        pair = source_bytes_101(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_102:
        pair = source_bytes_102(root)
        if pair is None:
            return False
        sources, code_sources = pair
    elif expected == SOURCE_HASHES_100:
        pair = source_bytes_100(root)
        if pair is None:
            return False
        sources, code_sources = pair
    else:
        legacy_sources = source_bytes(root, expected)
        if legacy_sources is None:
            return False
        sources = legacy_sources
        code_sources = legacy_sources
    functions = _FUNCTIONS if functions is None else functions
    decorated = _DECORATED if decorated is None else decorated
    sync_decorated = (
        SYNC_DECORATED_0230 if expected == SOURCE_HASHES_0230
        else SYNC_DECORATED_0231 if expected == SOURCE_HASHES_0231
        else SYNC_DECORATED_0232 if expected == SOURCE_HASHES_0232
        else SYNC_DECORATED_0233 if expected == SOURCE_HASHES_0233
        else SYNC_DECORATED_0234 if expected == SOURCE_HASHES_0234
        else SYNC_DECORATED_0235 if expected == SOURCE_HASHES_0235
        else SYNC_DECORATED_0236 if expected == SOURCE_HASHES_0236
        else SYNC_DECORATED_103 if expected == SOURCE_HASHES_103
        else SYNC_DECORATED_104 if expected == SOURCE_HASHES_104
        else SYNC_DECORATED_108 if expected == SOURCE_HASHES_108
        else SYNC_DECORATED_110 if expected == SOURCE_HASHES_110
        else SYNC_DECORATED_111 if expected == SOURCE_HASHES_111
        else SYNC_DECORATED_112 if expected == SOURCE_HASHES_112
        else SYNC_DECORATED_101 if expected == SOURCE_HASHES_101
        else SYNC_DECORATED_102 if expected == SOURCE_HASHES_102
        else SYNC_DECORATED_100 if expected == SOURCE_HASHES_100
        else frozenset()
    )
    modules = {"gateway.session_ingress": ingress, "gateway.session_authority": authority}
    try:
        for name, raw in sources.items():
            module = modules.get(name) or sys.modules.get(name)
            if module is None and name in optional_modules:
                continue
            # The native producer path imports this helper before entering the
            # admitted handler. Ordinary turns need not load it at all. Check
            # its pinned source now and its live binding whenever present;
            # provenance inspection must never execute an unknown loader.
            if module is None and name == "gateway.run_turn_followup_ack":
                claim = _claim_frame(ingress)
                if claim is not None:
                    turns = getattr(claim.get("authority"), "producer_turns", {})
                    row = claim.get("row")
                    if (isinstance(turns, dict) and isinstance(row, dict)
                            and row.get("admission_id") in turns):
                        return False
                continue
            if not isinstance(module, ModuleType):
                return False
            modules[name] = module
            path = root / (name.replace(".", "/") + ".py")
            filename = getattr(module, "__file__", None)
            if not isinstance(filename, str) or Path(filename).resolve() != path.resolve():
                return False
            code_raw = code_sources.get(name, raw)
            compiled = _compiled_source(code_raw, path)
            for qualified in functions[name]:
                owner, _, function_name = qualified.rpartition(".")
                function = getattr(getattr(module, owner) if owner else module, function_name)
                key = (name, qualified)
                if key in decorated or key in sync_decorated:
                    wrapped = _verified_contextmanager(
                        function, synchronous=key in sync_decorated
                    )
                    if wrapped is None:
                        return False
                    function = wrapped
                expected_defaults = _expected_function_defaults(
                    code_raw, qualified, vars(module), str(path)
                )
                if (not inspect.isfunction(function)
                        or expected_defaults is None
                        or not _defaults_match(function, expected_defaults)
                        or function.__globals__ is not vars(module)
                        or Path(function.__code__.co_filename).resolve() != path.resolve()
                        or _shape(function.__code__) != _shape(
                            _compiled_code(compiled, function_name, owner or None))):
                    return False
        lifecycle = modules["gateway.session_producer_lifecycle"]
        if expected in (
            SOURCE_HASHES_0230, SOURCE_HASHES_0231, SOURCE_HASHES_0232,
            SOURCE_HASHES_0233, SOURCE_HASHES_0234, SOURCE_HASHES_0235,
            SOURCE_HASHES_0236, SOURCE_HASHES_100, SOURCE_HASHES_104, SOURCE_HASHES_108, SOURCE_HASHES_110, SOURCE_HASHES_111, SOURCE_HASHES_112, SOURCE_HASHES_101, SOURCE_HASHES_102,
        ):
            settlement = modules.get("gateway.session_settlement_recovery")
            workers = modules.get("gateway.session_runtime_workers")
            contract = modules.get("gateway.session_contract")
            ingress_media = modules.get("gateway.session_ingress_media")
            if settlement is not None:
                # settle_and_deliver resolves these helpers through its own
                # module globals. A same-named replacement must not inherit
                # the pinned source hash of the file that defined the original.
                for helper in (
                    "settle_with_retry", "recover_failed_settlement",
                    "publish_terminal", "release_media_after_delivery",
                    "commit_and_publish", "_publish_completion",
                    "hand_collection_to_drain", "_collect_queued_media",
                    "_release_media",
                ):
                    bound = getattr(settlement, helper, None)
                    if (not inspect.isfunction(bound)
                            or bound.__globals__ is not vars(settlement)
                            or settlement.settle_and_deliver.__globals__[helper]
                            is not bound):
                        return False
                if (getattr(settlement, "drop_producer_turn", None)
                        is not lifecycle.drop_producer_turn):
                    return False
            if workers is not None and settlement is not None:
                track = getattr(workers, "track_mutation", None)
                if (not inspect.isfunction(track)
                        or track.__globals__ is not vars(workers)):
                    return False
                if expected in (SOURCE_HASHES_108, SOURCE_HASHES_110, SOURCE_HASHES_111, SOURCE_HASHES_112):
                    tracked_write = getattr(workers, "tracked_write", None)
                    run_claimed = getattr(
                        authority.SessionAuthority, "_run_claimed", None
                    )
                    run_admission = getattr(
                        settlement, "run_claimed_admission", None
                    )
                    settle = getattr(settlement, "settle_and_deliver", None)
                    if (
                        not inspect.isfunction(tracked_write)
                        or tracked_write.__globals__ is not vars(workers)
                        or not inspect.isfunction(run_claimed)
                        or run_claimed.__globals__ is not vars(authority)
                        or "_run_claimed" not in
                        authority.SessionAuthority._drain.__code__.co_names
                        or not inspect.isfunction(run_admission)
                        or run_admission.__globals__ is not vars(settlement)
                        or "run_claimed_admission" not in
                        run_claimed.__code__.co_names
                        or not {
                            "track_mutation", "settle_and_deliver",
                        }.issubset(set(run_admission.__code__.co_names))
                        or not inspect.isfunction(settle)
                        or run_admission.__globals__.get("settle_and_deliver")
                        is not settle
                    ):
                        return False
                    missing = object()
                    for module, name, canonical, required in (
                        (workers, "track_mutation", track, True),
                        (workers, "tracked_write", tracked_write, True),
                        (authority, "track_mutation", track, True),
                        (authority, "tracked_write", tracked_write, True),
                        (authority, "run_claimed_admission", run_admission, False),
                        (settlement, "track_mutation", track, False),
                        (settlement, "settle_and_deliver", settle, True),
                    ):
                        bound = vars(module).get(name, missing)
                        if bound is missing:
                            if required or name in vars(builtins):
                                return False
                        elif bound is not canonical:
                            return False
                elif not {"track_mutation", "settle_and_deliver"}.issubset(
                    set(authority.SessionAuthority._drain.__code__.co_names)
                ):
                    return False
            if contract is not None and (
                not hasattr(contract, "SessionActor")
                or hasattr(contract, "Principal")
                or getattr(authority, "SessionActor", None) is not contract.SessionActor
            ):
                return False
            if ingress_media is not None and settlement is not None:
                release = getattr(ingress_media, "release_admission_media", None)
                if (not inspect.isfunction(release)
                        or release.__globals__ is not vars(ingress_media)
                        or "release_admission_media" not in
                        settlement._release_media.__code__.co_names):
                    return False
        if expected in (
            SOURCE_HASHES_0233, SOURCE_HASHES_0234, SOURCE_HASHES_0235,
            SOURCE_HASHES_0236, SOURCE_HASHES_100, SOURCE_HASHES_104, SOURCE_HASHES_108, SOURCE_HASHES_110, SOURCE_HASHES_111, SOURCE_HASHES_112, SOURCE_HASHES_101, SOURCE_HASHES_102,
        ):
            persistence_mod = modules.get("gateway.session_persistence")
            if persistence_mod is None:
                return False
            auth_persistence = getattr(persistence_mod, "authority_persistence", None)
            if (not inspect.isfunction(auth_persistence)
                    or auth_persistence.__globals__ is not vars(persistence_mod)
                    or getattr(ingress, "authority_persistence", None) is not auth_persistence
                    or getattr(authority, "authority_persistence", None) is not auth_persistence):
                return False
            if settlement is not None and getattr(settlement, "authority_persistence", None) is not auth_persistence:
                return False
            automation = modules.get("gateway.session_automation")
            if automation is not None and getattr(automation, "authority_persistence", None) is not auth_persistence:
                return False
            assembly_mod = modules.get("persistence_assembly")
            if assembly_mod is not None and not isinstance(getattr(assembly_mod, "Persistence", None), type):
                return False
            context_mod = modules.get("persistence.core.context")
            if context_mod is not None and not isinstance(getattr(context_mod, "ProfileScope", None), type):
                return False
            sqlite_backend_mod = modules.get("persistence.sqlite._backend")
            if sqlite_backend_mod is not None and (
                not isinstance(getattr(sqlite_backend_mod, "SQLiteStore", None), type)
                or not isinstance(getattr(sqlite_backend_mod, "SQLiteBackend", None), type)
            ):
                return False
            sqlite_admissions_mod = modules.get("persistence.sqlite.authority.admissions")
            sqlite_admission_store_mod = modules.get("persistence.sqlite.authority._admission_store")
            sqlite_runtime_helper_mod = modules.get("persistence.sqlite.authority._runtime")
            sqlite_runtime_mod = modules.get("persistence.sqlite.authority.runtime")
            sqlite_ends_mod = modules.get("persistence.sqlite.authority._runtime_ends")
            if (sqlite_admissions_mod is not None and sqlite_admission_store_mod is not None
                    and getattr(sqlite_admissions_mod, "store", None) is not sqlite_admission_store_mod):
                return False
            if (sqlite_runtime_helper_mod is not None and sqlite_admissions_mod is not None
                    and getattr(sqlite_admissions_mod, "refused", None) is not getattr(sqlite_runtime_helper_mod, "refused", None)):
                return False
            if (sqlite_runtime_helper_mod is not None and sqlite_runtime_mod is not None
                    and getattr(sqlite_runtime_mod, "refused", None) is not getattr(sqlite_runtime_helper_mod, "refused", None)):
                return False
            if (sqlite_runtime_mod is not None and sqlite_ends_mod is not None
                    and getattr(sqlite_runtime_mod, "_runtime_ends", None) is not sqlite_ends_mod):
                return False
            if expected in (
                SOURCE_HASHES_0234, SOURCE_HASHES_0235, SOURCE_HASHES_0236, SOURCE_HASHES_100,
                SOURCE_HASHES_104, SOURCE_HASHES_108, SOURCE_HASHES_110, SOURCE_HASHES_111, SOURCE_HASHES_112, SOURCE_HASHES_101, SOURCE_HASHES_102,
            ):
                vocabulary_mod = modules.get("persistence.authority.vocabulary")
                if vocabulary_mod is not None:
                    retry_helper = getattr(vocabulary_mod, "retry_input", None)
                    if not inspect.isfunction(retry_helper):
                        return False
                    if (sqlite_admission_store_mod is not None
                            and getattr(sqlite_admission_store_mod, "retry_input", None) is not retry_helper):
                        return False
                    if (sqlite_runtime_helper_mod is not None
                            and getattr(sqlite_runtime_helper_mod, "retry_input", None) is not retry_helper):
                        return False
        if any(getattr(ingress, n, None) is not getattr(lifecycle, n)
               for n in ("producer_turn", "close_producer_turn")):
            return False
        if any(getattr(authority, n, None) is not getattr(lifecycle, n)
               for n in ("mark_producer_admission", "drop_producer_turn")):
            return False
        base = modules["gateway.platforms.base"]
        event = modules.get("gateway.platforms.event") or sys.modules.get("gateway.platforms.event")
        followup = modules.get("gateway.run_turn_followup_ack")
        if (event is None or ingress.ProcessingOutcome is not event.ProcessingOutcome
                or lifecycle.ProcessingOutcome is not event.ProcessingOutcome
                or (followup is not None and followup.BasePlatformAdapter
                    is not base.BasePlatformAdapter)):
            return False
        if (type(base._POST_DELIVERY_CALLBACK_TIMEOUT_SECONDS) not in (int, float)
                or base._POST_DELIVERY_CALLBACK_TIMEOUT_SECONDS != 30.0):
            return False
        if base.run_post_delivery_callback is not modules[
                "gateway.platforms.base_post_delivery"].run_post_delivery_callback:
            return False
        return True
    except (OSError, AttributeError, ImportError, TypeError, ValueError, SyntaxError, StopIteration):
        return False
