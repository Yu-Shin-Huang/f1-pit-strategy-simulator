"""Scoped agent controller: offline by default, with a bounded run-specific live adapter."""
import math
import json
from copy import deepcopy
from queue import Queue, Empty
from threading import Thread
from time import monotonic

from full_race.agent_contract import (AgentConfig, primitive, encode, decode_action,
    response_schema, validate_request, PUBLIC_RIVAL_FIELDS, OWN_FIELDS)
from full_race.controllers import (RaceControlAdaptiveController, StartingTireDecision,
                                   PaceDecision, PitDecision)
from full_race.models import SelectStartingTire, DriverPaceMode, Pit


class OfflineAgentController(RaceControlAdaptiveController):
    def __init__(self, car_id, config, base_plan, transport, agent_config=None):
        super().__init__(car_id, config, base_plan)
        self.transport = transport
        self.agent_config = agent_config or AgentConfig()
        self.records = []
        self._calls = 0
        self._mode = None
        self._pace_lap = None
        self._team_name = f'Team {car_id}'
        self._private_plan = None
        self._memory = None
        self._memory_revision = 0
        self._public_model = None
        self._payoff_table = None
        self._payoff_info = dict(status='disabled',rows_computed=0,rows_sent=0,table_bytes=0)
        self._payoff_builder = None
        if self.agent_config.payoff_assistance:
            from full_race.agent_payoffs import TeamPayoffBuilder
            self._payoff_builder = TeamPayoffBuilder(car_id,config,base_plan)

    @property
    def private_plan(self):
        return deepcopy(self._private_plan)

    @property
    def memory(self):
        return deepcopy(self._memory)

    def _prepare_forecasts(self, observation, stage, commitments=()):
        self._payoff_table = None
        self._payoff_info = dict(status='disabled',rows_computed=0,rows_sent=0,table_bytes=0)
        if self._payoff_builder is None: return
        try:
            self._payoff_table = self._payoff_builder.build(observation,stage,
                self._mode if stage == 'PIT' else None,commitments)
            self._payoff_info.update(status='included',rows_computed=self._payoff_table['row_count'],
                                     rows_sent=self._payoff_table['row_count'],table_bytes=len(encode(self._payoff_table).encode()))
        except Exception as error:
            self._payoff_table = None
            self._payoff_info.update(status='omitted_forecast_error',error=f'{type(error).__name__}: {str(error)[:160]}')

    def _request(self, stage, lap, observation, legal, fallback, validator=None):
        recovery = getattr(self.transport, 'recovery', None)
        if recovery is not None:
            self.checkpoint_before_decision(stage, lap)
        result = self._request_impl(stage, lap, observation, legal, fallback, validator)
        if recovery is not None:
            recovery.validated(self.car_id, self.records[-1])
        return result

    def _request_impl(self, stage, lap, observation, legal, fallback, validator=None):
        settings = self.agent_config
        # Never deliver mutable observations or other team objects to a transport.
        recent = self.records[-settings.recent_decisions:] if settings.recent_decisions else []
        planning = settings.pre_race_planning
        memory_enabled = settings.memory_enabled
        memory_before = self.memory
        memory_error, memory_status, proposed_memory = None, 'disabled' if not memory_enabled else 'unchanged', None
        from full_race.agent_planning import profile_context
        payload = dict(version='pi-agent-v5' if settings.informed_context else 'pi-agent-v4' if settings.payoff_assistance else 'pi-agent-v3' if memory_enabled else 'pi-agent-v2' if planning else 'pi-agent-v1', team_id=self.car_id,
                       provider=settings.provider, model=settings.model, stage=stage, lap=lap,
                       instruction=('Use your competent fictional profile as a soft preference, not a forced action. '
                                    'Plans are advisory; follow the schema and current legal actions. No tools.' if planning else
                                    'Choose one legal action; return its fields plus a short reason. No tools.'),
                       observation=observation, legal_actions=legal,
                       context=dict(team_identity=dict(id=self.car_id,name=self._team_name),
                                    personality=profile_context(settings.profile) if planning else None,
                                    private_plan=self.private_plan if planning else None, memory_summary=memory_before,
                                    payoff_forecasts=deepcopy(self._payoff_table)),
                       response_schema=response_schema(stage,planning,memory_enabled,settings.informed_context),
                       recent_decisions=[dict(stage=r['stage'], lap=r['lap'], action=r['action']) for r in recent])
        if memory_enabled:
            payload['instruction'] += (' Optional memory_update replaces only your bounded private strategy notes. '
                                       'Current observations and legal actions are authoritative, not memory notes.')
        if settings.informed_context:
            from full_race.agent_model_brief import own_progress, instruction
            payload['context']['public_model'] = deepcopy(self._public_model)
            payload['context']['own_progress'] = own_progress(observation,stage,lap,self.records,self._public_model,self.private_plan)
            payload['instruction'] += instruction(stage)
        if settings.response_recovery and settings.response_recovery_instruction:
            payload['instruction'] += ' Keep reason at most 240 characters and pit justification fields at most 140 characters; return one JSON object without prose.'
        guidance=''
        if settings.payoff_guidance and payload['context']['payoff_forecasts'] is not None:
            from full_race.agent_payoff_guidance import payoff_instruction
            guidance=payoff_instruction();payload['instruction']+=guidance
        request = encode(payload)
        payoff_info = deepcopy(self._payoff_info)
        payoff_info['request_bytes_with_table'] = len(request.encode())
        if self._payoff_table is not None and (payoff_info['table_bytes'] > settings.payoff_max_bytes or len(request.encode()) > settings.max_request_bytes):
            payoff_info.update(status='omitted_table_budget' if payoff_info['table_bytes'] > settings.payoff_max_bytes else 'omitted_request_budget',rows_sent=0)
            payload['context']['payoff_forecasts'] = None
            if guidance: payload['instruction']=payload['instruction'][:-len(guidance)]
            payload['instruction'] += ' Numerical forecasts omitted by the payload budget; choose from legal actions.'
            request = encode(payload)
        payoff_info['request_bytes_final'] = len(request.encode())
        raw, error, reason = None, None, 'Deterministic legal planner fallback'
        transport_attempted = False
        action = fallback
        output_cap = settings.start_max_output_tokens if planning and stage == 'START' else settings.max_output_tokens
        if memory_enabled and stage != 'START': output_cap = settings.memory_max_output_tokens
        if settings.response_recovery:
            return self._recover_request(payload,stage,lap,legal,fallback,validator,output_cap,payoff_info)
        try:
            validate_request(payload)
            # Unknown paid transports are blocked; only the separately authorized bounded adapter is permitted.
            if getattr(self.transport, 'paid', True) is not False:
                from full_race.pi_live import AuthorizedPiTransport
                if not isinstance(self.transport, AuthorizedPiTransport):
                    raise PermissionError('Paid transport requires the authorized bounded live adapter')
            if len(request.encode()) > settings.max_request_bytes:
                raise ValueError('request byte budget exceeded')
            if self._calls >= settings.max_calls:
                raise ValueError('call budget exhausted')
            self._calls += 1
            queue = Queue(maxsize=1)
            def run():
                try:
                    queue.put((True, self.transport.complete(request, timeout_seconds=settings.timeout_seconds,
                                                             max_output_tokens=output_cap)))
                except Exception as exception:
                    queue.put((False, exception))
            started = monotonic()
            transport_attempted = True
            Thread(target=run, daemon=True).start()
            try:
                success, result = queue.get(timeout=settings.timeout_seconds)
            except Empty:
                raise TimeoutError('offline transport deadline exceeded') from None
            if monotonic()-started > settings.timeout_seconds:
                raise TimeoutError('offline transport deadline exceeded')
            if not success:
                raise result
            raw = result
            # UTF-8 bytes are a conservative token upper bound for these JSON responses.
            if isinstance(raw, str) and len(raw.encode()) > output_cap and not getattr(self.transport,'verified_token_usage',False):
                raise ValueError('conservative output token budget exceeded')
            action, reason, proposed_memory = decode_action(raw, stage, legal, settings, with_memory=True)
            if validator is not None:
                action = validator(action)
            if memory_enabled and proposed_memory is not None:
                from full_race.agent_memory import validate_memory
                try:
                    accepted = validate_memory(proposed_memory,self.car_id,settings.memory_max_bytes)
                    self._memory = accepted
                    self._memory_revision += 1
                    memory_status = 'accepted'
                except ValueError as exception:
                    memory_error = str(exception)
                    memory_status = 'rejected'
        except Exception as exception:
            if getattr(self.transport, 'recovery', None) is not None:
                from full_race.agent_checkpoint import RecoveryPaused
                raise RecoveryPaused('decision failed; recovery run paused') from exception
            action = fallback
            reason = 'Deterministic legal planner fallback'
            error = f'{type(exception).__name__}: {str(exception)[:200]}'
            if memory_enabled: memory_status = 'retained_after_action_failure'
        self.records.append(dict(team_id=self.car_id, stage=stage, lap=lap, request=payload,
                                 raw_response=raw, action=dict(action), reason=reason,
                                 used_fallback=error is not None, error=error,
                                 transport_attempted=transport_attempted,
                                 memory_before=memory_before,memory_after=self.memory,
                                 memory_status=memory_status,memory_error=memory_error,
                                 memory_proposal=deepcopy(proposed_memory),
                                 memory_revision=self._memory_revision,
                                 payoff_info=payoff_info,payoff_table=deepcopy(self._payoff_table),
                                 api_requests=(getattr(self.transport,'last_api_requests',0) if transport_attempted else 0),
                                 api_cost_usd=(getattr(self.transport,'last_charge_usd',0.))))
        if settings.informed_context:
            self.records[-1]['pit_justification'] = (json.loads(raw).get('pit_justification') if error is None else None)
        return action, reason

    def _recovery_call(self,request,output_cap):
        settings=self.agent_config
        if self._calls>=settings.max_calls: raise ValueError('call budget exhausted')
        self._calls+=1
        queue=Queue(maxsize=1)
        def run():
            try:
                queue.put((True,self.transport.complete(request,timeout_seconds=settings.timeout_seconds,
                                                        max_output_tokens=output_cap)))
            except Exception as exception: queue.put((False,exception))
        started=monotonic();Thread(target=run,daemon=True).start()
        try: success,result=queue.get(timeout=settings.timeout_seconds)
        except Empty: raise TimeoutError('transport deadline exceeded') from None
        if monotonic()-started>settings.timeout_seconds: raise TimeoutError('transport deadline exceeded')
        if not success: raise result
        return result

    def _recover_request(self,payload,stage,lap,legal,fallback,validator,output_cap,payoff_info):
        from full_race.agent_response_recovery import repair_response,correction_request,POLICY_VERSION
        settings=self.agent_config;current=deepcopy(payload);attempts=[]
        action=fallback;reason='Deterministic legal planner fallback';raw=None;error=None
        accepted=None;warnings=[];proposed_memory=None;memory_error=None
        memory_before=self.memory;memory_status='unchanged' if settings.memory_enabled else 'disabled'
        skipped=None
        try:
            if getattr(self.transport,'paid',True) is not False:
                from full_race.pi_live import AuthorizedPiTransport
                if not isinstance(self.transport,AuthorizedPiTransport):
                    raise PermissionError('Paid transport requires the authorized bounded live adapter')
            for index in range(1+settings.max_correction_attempts):
                validate_request(current);wire=encode(current)
                if len(wire.encode())>settings.max_request_bytes: raise ValueError('request byte budget exceeded')
                if self._calls>=settings.max_calls: raise ValueError('call budget exhausted')
                attempt=dict(request=deepcopy(current),is_correction=index>0,transport_attempted=True,
                    raw_response=None,normalized_response=None,warnings=[],validation_error=None,
                    transport_error=None,api_requests=0,api_cost_usd=0.)
                attempts.append(attempt)
                try:
                    raw=self._recovery_call(wire,output_cap);attempt['raw_response']=raw
                except Exception as exception:
                    attempt['transport_error']=f'{type(exception).__name__}: {str(exception)[:200]}'
                    raise  # Never resend on timeout, transport failure or unknown charges.
                finally:
                    attempt['api_requests']=getattr(self.transport,'last_api_requests',0)
                    attempt['api_cost_usd']=getattr(self.transport,'last_charge_usd',0.)
                if not isinstance(raw,str) or len(raw.encode())>settings.max_response_bytes:
                    raise ValueError('response type or size invalid')
                if len(raw.encode())>output_cap and not getattr(self.transport,'verified_token_usage',False):
                    raise ValueError('conservative output token budget exceeded')
                try:
                    normalized,local_warnings=repair_response(raw,settings,stage)
                    attempt['normalized_response']=normalized;attempt['warnings']=local_warnings
                    decoded,decoded_reason,proposed=decode_action(normalized,stage,legal,settings,with_memory=True)
                    if validator is not None: decoded=validator(decoded)
                except (ValueError,TypeError,KeyError) as exception:
                    attempt['validation_error']=f'{type(exception).__name__}: {str(exception)[:200]}'
                    if index>=settings.max_correction_attempts:
                        skipped='correction_limit_reached';raise
                    if self._calls>=settings.max_calls:
                        skipped='call_budget_exhausted';raise
                    if getattr(self.transport,'paid',False) and not getattr(self.transport,'correction_calls_authorized',False):
                        skipped='paid_correction_not_authorized';raise
                    permission=getattr(self.transport,'permits_correction',None)
                    if permission is not None and not permission(encode(current)):
                        skipped='transport_did_not_authorize_correction';raise
                    corrected=correction_request(payload,raw,exception)
                    if len(encode(corrected).encode())>settings.max_request_bytes:
                        skipped='correction_request_exceeds_budget';raise
                    current=corrected;continue
                action,reason,proposed_memory=decoded,decoded_reason,proposed
                accepted=normalized;warnings=local_warnings
                if settings.memory_enabled and proposed_memory is not None:
                    from full_race.agent_memory import validate_memory
                    try:
                        self._memory=validate_memory(proposed_memory,self.car_id,settings.memory_max_bytes)
                        self._memory_revision+=1;memory_status='accepted'
                    except ValueError as exception:
                        memory_error=str(exception);memory_status='rejected'
                break
        except Exception as exception:
            validation_fallback=(bool(attempts) and bool(attempts[-1].get('validation_error'))
                and skipped=='correction_limit_reached'
                and getattr(self.transport,'validation_fallback_authorized',False))
            if getattr(self.transport, 'recovery', None) is not None and not validation_fallback:
                from full_race.agent_checkpoint import RecoveryPaused
                raise RecoveryPaused('decision failed; recovery run paused') from exception
            action=fallback;reason='Deterministic legal planner fallback'
            error=f'{type(exception).__name__}: {str(exception)[:200]}'
            if settings.memory_enabled: memory_status='retained_after_action_failure'
        record=dict(team_id=self.car_id,stage=stage,lap=lap,request=deepcopy(payload),raw_response=raw,
            action=dict(action),reason=reason,used_fallback=error is not None,error=error,
            transport_attempted=bool(attempts),memory_before=memory_before,memory_after=self.memory,
            memory_status=memory_status,memory_error=memory_error,memory_proposal=deepcopy(proposed_memory),
            memory_revision=self._memory_revision,payoff_info=payoff_info,payoff_table=deepcopy(self._payoff_table),
            api_requests=sum(row['api_requests'] for row in attempts),api_cost_usd=sum(row['api_cost_usd'] for row in attempts),
            response_handling_policy=POLICY_VERSION,attempts=attempts,normalized_response=accepted,
            format_warnings=warnings,correction_attempted=len(attempts)>1,
            correction_succeeded=len(attempts)>1 and error is None,correction_skipped_reason=skipped)
        if settings.informed_context:
            record['pit_justification']=json.loads(accepted).get('pit_justification') if accepted is not None else None
        self.records.append(record)
        return action,reason

    def choose_starting_tire(self, observation):
        if observation.car_id != self.car_id:
            raise ValueError('wrong private team observation')
        super().choose_starting_tire(observation)
        self.records.clear()
        self._calls = 0
        self._pace_lap = None
        self._team_name = observation.display_name
        self._private_plan = None
        self._memory = None
        self._memory_revision = 0
        self._payoff_table = None
        self._payoff_info = dict(status='not_applicable' if self.agent_config.payoff_assistance else 'disabled',
                                 rows_computed=0,rows_sent=0,table_bytes=0)
        if self._payoff_builder is not None: self._payoff_builder.reset()
        if self.agent_config.pre_race_planning:
            from full_race.agent_planning import PROFILES
            if self.agent_config.profile != 'neutral':
                self._team_name = PROFILES[self.agent_config.profile]['name']
        legal = [dict(set_id=tire.set_id) for tire in observation.available_tire_sets]
        data = primitive(dict(race_name=observation.race_name, race_laps=observation.race_laps,
            configured_grid_position=observation.configured_grid_position, public_grid=observation.public_grid,
            available_tire_sets=observation.available_tire_sets, compound_models=observation.compound_models,
            car_performance=observation.car_performance))
        data['rules'] = primitive(self.config.rules)
        data['race_parameters'] = primitive(dict(track_base_time=self.config.track_base_time,
            pit_loss=self.config.pit_loss, lap_1_fuel_time_loss=self.config.lap_1_fuel_time_loss,
            pace_mode_models=self.config.pace_mode_models,
            race_control_mode=self.config.race_control_mode,
            race_control_beliefs=self.config.markov_race_control,
            vsc_parameters=self.config.vsc_parameters,safety_car_parameters=self.config.safety_car_parameters,
            pit_reaction_time_seconds=self.config.pit_reaction_time_seconds))
        if self.agent_config.informed_context:
            from full_race.agent_model_brief import model_brief
            self._public_model = model_brief(self.config,data['car_performance'])
        fallback = dict(set_id=self.plan.starting_tire_set_id)
        validator = None
        if self.agent_config.pre_race_planning:
            from full_race.agent_planning import fallback_private_plan, validate_private_plan
            fallback['private_plan'] = fallback_private_plan(self.car_id,self.plan,self.config)
            def validator(action):
                return {**action,'private_plan':validate_private_plan(action['private_plan'],self.car_id,action['set_id'],self.config)}
        action, reason = self._request('START', None, data, legal, fallback,validator)
        if self.agent_config.pre_race_planning:
            self._private_plan = deepcopy(action['private_plan'])
        return StartingTireDecision(self.car_id, SelectStartingTire(action['set_id']), reason)

    def _view(self, observation):
        if observation.car_id != self.car_id:
            raise ValueError('wrong private team observation')
        return primitive(dict(lap=observation.shared.lap, race_laps=observation.shared.race_laps,
            rules=self.config.rules, pit_reaction_time_seconds=self.config.pit_reaction_time_seconds,
            race_control=observation.shared.race_control, classification=observation.shared.classification,
            pit_traffic_forecast=observation.shared.pit_traffic_forecast,
            own={key:getattr(observation.own,key) for key in OWN_FIELDS},
            competitors=[{key:getattr(rival,key) for key in PUBLIC_RIVAL_FIELDS} for rival in observation.competitors]))

    def _candidates(self, observation):
        state = self._strategy_state(observation)
        result = self._solver.solve_state(state, observation.shared.race_control)
        candidates = tuple(item for item in result.evaluations if math.isfinite(item.expected_total_time))
        if not candidates:
            raise ValueError('no legally finishable action exists')
        return candidates

    def choose_pace(self, observation):
        data = self._view(observation)
        candidates = self._candidates(observation)
        self._prepare_forecasts(observation,'PACE')
        legal = [dict(mode=mode) for mode in dict.fromkeys(item.action.mode.value for item in candidates)]
        fallback = min(candidates, key=lambda item:item.expected_total_time).action
        action, reason = self._request('PACE', observation.shared.lap, data, legal, dict(mode=fallback.mode.value))
        self._mode = DriverPaceMode(action['mode'])
        self._pace_lap = observation.shared.lap
        return PaceDecision(self.car_id, self._mode, reason)

    def choose_pit(self, observation):
        race = observation.race
        if self._pace_lap != race.shared.lap:
            raise ValueError('private pace must be committed first')
        data = self._view(race)
        data['committed_own_pace'] = self._mode.value
        data['visible_commitments'] = primitive(observation.earlier_decisions)
        self._prepare_forecasts(race,'PIT',observation.earlier_decisions)
        candidates = [item for item in self._candidates(race) if item.action.mode is self._mode]
        legal = [dict(destination_set_id=item.action.set_id if isinstance(item.action, Pit) else None)
                 for item in candidates]
        fallback = min(candidates, key=lambda item:item.expected_total_time).action
        action, reason = self._request('PIT', race.shared.lap, data, legal,
            dict(destination_set_id=fallback.set_id if isinstance(fallback, Pit) else None))
        return PitDecision(self.car_id, action['destination_set_id'], reason)
