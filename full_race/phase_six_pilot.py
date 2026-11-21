"""Bounded, fully enabled 61-lap feasibility probe (research interpreter only)."""
from dataclasses import replace
import signal
import time
from full_race.monte_carlo import default_experiment, run_batch, format_batch


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds', type=int, default=120)
    parser.add_argument('--forecast-laps', type=int, default=None)
    args = parser.parse_args()
    def timeout(*_):
        raise TimeoutError('61-lap pilot exceeded its declared runtime budget')
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(args.seconds)
    started = time.perf_counter()
    print('61 laps; all three pace modes, interactions and Markov race control enabled.', flush=True)
    print('Preparing nominal plans and windows...', flush=True)
    try:
        experiment = replace(default_experiment((42,), 61), assignments=(('game', 'fixed', 'reactive'),))
        experiment = replace(experiment, config=replace(experiment.config, markov_forecast_laps=args.forecast_laps))
        batch = run_batch(experiment, lap_progress=lambda seed, assignment, lap:
                          print(f'Lap {lap.completed_lap}/61 elapsed={time.perf_counter()-started:.2f}s', flush=True))
        print(format_batch(batch), flush=True)
        if batch.failures:
            raise SystemExit(1)
    except TimeoutError as error:
        print(f'INCOMPLETE: {error}; elapsed={time.perf_counter()-started:.2f}s', flush=True)
        raise SystemExit(1)
    finally:
        signal.alarm(0)


if __name__ == '__main__':
    main()
