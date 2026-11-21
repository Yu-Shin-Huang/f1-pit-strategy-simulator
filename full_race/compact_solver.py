"""Exact scalar GREEN Bellman kernel; no physical approximation or wear rounding."""
import math
from full_race.models import StayOut, Pit


class CompactGreenSolver:
    def __init__(self, config, performance, schedule=None):
        self.config, self.performance, self.schedule = config, performance, schedule
        self.tires = config.available_inventory.sets
        self.indices = {tire.set_id: index for index,tire in enumerate(self.tires)}
        self.models = tuple(config.compound_model(tire.compound) for tire in self.tires)
        self.modes = config.pace_mode_models
        self.stays = tuple(StayOut(mode.mode) for mode in self.modes)
        self.pits = tuple(tuple(Pit(tire.set_id, mode.mode) for mode in self.modes) for tire in self.tires)
        self.cache = {}
        self.hits = 0
        count = len(self.tires)
        self.legal_terminal = {}
        for mask in range(1<<count):
            used = [tire for index,tire in enumerate(self.tires) if not mask & (1<<index)]
            stops = len(used)-1
            self.legal_terminal[mask] = (len({tire.compound for tire in used}) >= config.rules.minimum_distinct_dry_compounds
                                         and (schedule is None or stops==len(schedule)))

    def solve_state(self, state):
        mask = sum(1<<self.indices[tire.set_id] for tire in state.remaining_tires.sets)
        return self.solve(state.lap, self.indices[state.current_tire.set_id], mask,
                          state.warmup_step, state.effective_wear_units)

    def solve(self, lap, current, mask, warmup, wear):
        key = lap,current,mask,warmup,wear
        cached = self.cache.get(key)
        if cached is not None:
            self.hits += 1
            return cached
        config = self.config
        if lap > config.race_laps:
            result = (0.0 if self.legal_terminal[mask] else math.inf, None)
            self.cache[key] = result
            return result
        model, performance = self.models[current], self.performance
        fuel = config.lap_1_fuel_time_loss*((config.race_laps-lap+1)/config.race_laps)
        effective = wear/100
        degradation = (model.alpha*effective+model.beta*effective**2)*performance.degradation_multiplier
        warming = (model.warmup_profile[warmup] if warmup<len(model.warmup_profile) else 0)*performance.warmup_multiplier
        fixed = config.track_base_time+fuel+model.pace_offset+performance.clean_air_pace_offset
        required = self.schedule.get(lap) if self.schedule is not None else None
        best, action = math.inf, None
        if required is None:
            for index, mode in enumerate(self.modes):
                immediate = fixed+mode.lap_time_adjustment+degradation+warming
                cost = immediate+self.solve(lap+1,current,mask,min(warmup+1,len(model.warmup_profile)),wear+mode.wear_increment_units)[0]
                if cost < best:
                    best,action = cost,self.stays[index]
        stops = len(self.tires)-mask.bit_count()-1
        if lap < config.race_laps and stops < config.rules.maximum_stops:
            for destination,tire in enumerate(self.tires):
                if not mask & (1<<destination) or tire.compound==self.tires[current].compound:
                    continue
                if self.schedule is not None and required != tire.set_id:
                    continue
                future = self.solve(lap+1,destination,mask^(1<<destination),0,tire.initial_age*100)[0]
                for index,mode in enumerate(self.modes):
                    cost = fixed+mode.lap_time_adjustment+degradation+warming+config.pit_loss+future
                    if cost < best:
                        best,action = cost,self.pits[destination][index]
        result = best,action
        self.cache[key] = result
        return result
