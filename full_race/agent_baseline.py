"""Previous v5 prompt with local-only response repair. Never authorizes API calls."""
from full_race.agent_contract import AgentConfig

PROMPT_PROFILE='previous-v5-prompt-local-repair-v1'


def baseline_agent_settings(*,payoff_assistance=True):
    """Restore the recorded pre-guidance wording; keep free parser repairs.

    Repair is local and does not affect the prompt or require another call.
    Failed requests and existing experiment records retain their own settings.
    """
    return AgentConfig(pre_race_planning=True,memory_enabled=True,
        informed_context=True,payoff_assistance=payoff_assistance,
        payoff_guidance=False,response_recovery=True,response_recovery_instruction=False,
        max_correction_attempts=0,timeout_seconds=75,max_calls=123,
        max_output_tokens=768,start_max_output_tokens=1024,memory_max_output_tokens=768,
        max_request_bytes=32000,payoff_max_bytes=24000)
