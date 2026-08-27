# LUNA backend acceptance traceability

Evidence in this file refers to the executable tests in `backend/tests`. The
current local run is `74 passed`; coverage is `94.55%`; `compileall` passed.
An actual Uvicorn process smoke test also returned HTTP 200 from
`POST /api/session` and produced a valid session token.

## Rule document section 16 (29 items)

| # | Implementation | Automated evidence | Result |
|---:|---|---|---|
| 1 | `app/domain/engine.py:start_hand` | `test_rules_acceptance_29.py::test_rule_01_three_to_eight_start_and_order` | PASS |
| 2 | `app/domain/engine.py:_button_cursor,_next_seat` | `test_rules_acceptance_29.py::test_rule_02_button_skips_out_seat` | PASS |
| 3 | `app/domain/engine.py:start_hand` heads-up branch | `test_rules_acceptance_29.py::test_rule_03_heads_up_blinds_and_action` | PASS |
| 4 | `app/domain/engine.py:legal_actions,act` | `test_rules_acceptance_29.py::test_rule_04_all_action_kinds_have_boundaries` | PASS |
| 5 | `app/domain/engine.py:act` raise increment | `test_rules_acceptance_29.py::test_rule_05_raise_increment_updates` | PASS |
| 6 | `app/domain/engine.py:legal_actions` short all-in rights | `test_rules_acceptance_29.py::test_rule_06_short_all_in_does_not_reopen_raise` | PASS |
| 7 | `app/domain/engine.py:_post_blind` | `test_rules_acceptance_29.py::test_rule_07_short_blind_becomes_all_in` | PASS |
| 8 | `app/domain/engine.py:_advance,_settle_fold` | `test_rules_acceptance_29.py::test_rule_08_fold_ends_hand_immediately` | PASS |
| 9 | `app/domain/engine.py:_next_street` | `test_rules_acceptance_29.py::test_rule_09_all_in_runs_all_community_streets` | PASS |
| 10 | `app/domain/pots.py:build_pots` | `test_rules_acceptance_29.py::test_rule_10_main_and_multiple_side_pots` | PASS |
| 11 | `app/domain/pots.py:build_pots` eligibility | `test_rules_acceptance_29.py::test_rule_11_folded_contributes_but_cannot_win` | PASS |
| 12 | `app/domain/pots.py:build_pots` refunds | `test_rules_acceptance_29.py::test_rule_12_single_contributor_level_is_refund` | PASS |
| 13 | `app/domain/evaluator.py:evaluate` | `test_rules_acceptance_29.py::test_rule_13_all_hand_categories_and_comparisons` | PASS |
| 14 | `app/domain/evaluator.py:straight_high` | `test_rules_acceptance_29.py::test_rule_14_wheel_is_lowest_straight` | PASS |
| 15 | `app/domain/evaluator.py:HandValue` comparison | `test_rules_acceptance_29.py::test_rule_15_board_best_hand_is_tie` | PASS |
| 16 | `app/domain/engine.py:_settle_showdown` split/odd chip | `test_rules_acceptance_29.py::test_rule_16_split_and_odd_chip` | PASS |
| 17 | `app/application/table_service.py:_auto_turn` fallback | `test_rules_acceptance_29.py::test_rule_17_timeout_and_agent_fallback` | PASS |
| 18 | `app/main.py` per-token idempotency cache | `test_http.py::test_protocol_commands_and_idempotency`, `test_rules_acceptance_29.py::test_rule_18_duplicate_command_is_replay_safe` | PASS |
| 19 | `app/domain/engine.py:act` validation before mutation | `test_rules_acceptance_29.py::test_rule_19_illegal_action_does_not_change_version_or_turn` | PASS |
| 20 | `app/domain/engine.py:_assert_chip_conservation` | `test_rules_acceptance_29.py::test_rule_20_chip_conservation_after_settlement` | PASS |
| 21 | `app/adapters/player_view_projector.py:project` | `test_rules_acceptance_29.py::test_rule_21_player_view_hides_private_information` | PASS |
| 22 | `app/domain/engine.py:fixed_deck` | `test_rules_acceptance_29.py::test_rule_22_fixed_deck_is_reproducible` | PASS |
| 23 | `app/domain/engine.py:_button_cursor` | `test_rules_acceptance_29.py::test_rule_23_button_advances_across_sparse_seats` | PASS |
| 24 | `app/domain/engine.py:start_hand` heads-up transition | `test_rules_acceptance_29.py::test_rule_24_three_to_two_switches_heads_up` | PASS |
| 25 | `app/domain/pots.py` refund versus eligible winner | `test_rules_acceptance_29.py::test_rule_25_refund_differs_from_single_candidate_win` | PASS |
| 26 | `app/application/table_service.py:deadline` | `test_rules_acceptance_29.py::test_rule_26_deadline_survives_snapshot_refresh` | PASS |
| 27 | `app/application/table_service.py:_auto_next_hand` stop condition | `test_rules_acceptance_29.py::test_rule_27_match_over_stops_next_hand` | PASS |
| 28 | `app/application/table_service.py:leave_match` | `test_rules_acceptance_29.py::test_rule_28_leave_resets_state_and_preserves_seats` | PASS |
| 29 | injected RNG/fixed deck boundary | `test_rules_acceptance_29.py::test_rule_29_think_delay_does_not_change_rule_result` | PASS |

## Client commands

The ten commands (`sit_ai`, `remove_seat`, `start_match`, `action`, `pause`,
`resume`, `next_hand`, `leave_match`, `resync`, `ping`) are parsed by strict
Pydantic payload models in `app/transport/schemas.py` and dispatched by
`app/application/table_service.py`. Success/error lifecycle coverage is in
`tests/test_command_contract.py::test_all_ten_commands_and_lifecycle_errors`;
typed payload coverage is in `tests/test_payload_models.py::test_each_command_has_typed_payload`.

## Server events and envelope

`app/main.py` emits authoritative `state` before each `event`. The event kinds
are `hand_started`, `blinds_posted`, `hole_cards_dealt`, `community_dealt`,
`player_action`, `pot_collected`, `showdown_revealed`, `pot_awarded`, and
`player_eliminated`; settlement uses `hand_result` and may use `match_over`.
Ordering and multi-connection sequence behavior are covered by
`tests/test_application.py::test_broadcast_sends_authoritative_state_then_event`
and `tests/test_application.py::test_auto_turn_emits_settlement_events_and_next_hand`.

## Error and connection contracts

Strict invalid messages, action enum validation, error mapping, duplicate
message replay, and rate limiting are covered by `tests/test_http.py`,
`tests/test_strict_protocol.py`, `tests/test_error_mapping.py`, and
`tests/test_command_contract.py`. Close codes 4001, 4004, and 4009 are covered
by `tests/test_command_contract.py::test_all_ws_close_codes`.

## Known-scope notes

- This is the requested single-process `local` table MVP; state is deliberately
  in memory and there is no database, Redis, authentication, or spectator mode.
- Rule AI is local and deterministic when a seed is injected. DeepSeek is a
  runtime adapter with three roles, a fixed model, strict JSON decisions, an
  optional HTTP client, lock-free request scheduling, and Fake Client tests in
  `tests/test_deepseek.py` (12 tests).
- DeepSeek acceptance items 1-12 are covered by
  `tests/test_deepseek.py::test_rule_roles_have_distinct_configs`,
  `test_three_deepseek_players_use_own_context_and_strict_output`,
  `test_deepseek_response_rejects_extra_fields_invalid_action_and_amount`,
  `test_unconfigured_provider_is_explicit`,
  `test_client_sends_fixed_model_json_and_thinking_configuration`,
  `test_outlaw_disables_thinking_and_uses_temperature`,
  `test_transient_http_errors_retry_once`,
  `test_non_transient_http_error_is_not_retried`,
  `test_empty_and_malformed_provider_responses_fail_closed`,
  `test_deepseek_type_can_be_seated_only_when_configured`,
  `test_missing_key_does_not_disable_rule_ai_but_rejects_deepseek`, and
  `test_deepseek_scheduler_uses_provider_timeout_and_keeps_request_outside_lock`.
- Docker files are maintained as an optional packaging path. Docker Desktop is
  not installed in the current environment, so container build/smoke evidence
  cannot be claimed from this workspace.
