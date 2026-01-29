# Dependency Analysis: dynabots

## Summary

| Metric | Value |
|--------|-------|
| Python Files Analyzed | 41 |
| Standard Library Imports | 15 |
| Third-Party Imports | 8 |
| Local Imports | 38 |

## Third-Party Dependencies

- `agent`
- `aiohttp`
- `asyncpg`
- `azure`
- `botbuilder`
- `pytest`
- `setuptools`
- `shared_services`

## Most Imported Modules

| Module | Imported By (count) |
|--------|---------------------|
| `shared_services` | 17 |
| `dynabots` | 7 |
| `.value_objects.task_result` | 5 |
| `.entities.dag_node` | 4 |
| `pytest` | 3 |
| `.pattern_normalizer` | 3 |
| `.domain.entities.workflow` | 2 |
| `.domain.entities.intent` | 2 |
| `.intent_classifier` | 2 |
| `.pattern_cache` | 2 |
| `.entities.dag` | 2 |
| `.entities.intent` | 2 |
| `.entities.workflow` | 2 |
| `botbuilder` | 2 |
| `setuptools` | 1 |

## Files with Most Imports

| File | Import Count |
|------|--------------|
| `dynabots.orchestrator` | 15 |
| `dynabots.domain.services.__init__` | 9 |
| `dynabots.__init__` | 6 |
| `dynabots.domain.services.conditional_executor` | 5 |
| `examples.register_all_three_agents` | 4 |
| `dynabots.domain.services.cached_intent_classifier` | 4 |
| `dynabots.domain.services.context_manager` | 4 |
| `dynabots.domain.services.dag_builder` | 3 |
| `dynabots.domain.entities.workflow` | 3 |
| `dynabots.adapters.teams.adaptive_card_updater` | 3 |
| `examples.simple_workflow_example` | 2 |
| `examples.full_integration_example` | 2 |
| `tests.test_agent_registry` | 2 |
| `tests.test_task_result` | 2 |
| `tests.test_dag_node` | 2 |