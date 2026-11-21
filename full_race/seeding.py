"""Stable, versioned seeds for private environment execution and replay."""

from dataclasses import dataclass
import hashlib

SEED_VERSION = "sha256-v1"
STREAM_NAMES = ("race_control", "passing", "background_traffic")


def derive_seed(race_seed: int, stream: str) -> int:
    """Derive by name, so adding another stream cannot shift existing seeds."""
    if isinstance(race_seed, bool) or not isinstance(race_seed, int):
        raise TypeError("race_seed must be an integer")
    if not isinstance(stream, str) or not stream:
        raise ValueError("stream must be a nonempty string")
    payload = f"f1-race:{SEED_VERSION}:{race_seed}:{stream}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest(), "big")


@dataclass(frozen=True)
class RaceSeedMetadata:
    race_seed: int | None
    derivation_version: str
    race_control: int
    passing: int
    background_traffic: int
    retirement: int = 0
    physics: int = 0


def seed_metadata(config) -> RaceSeedMetadata:
    """Resolve master mode or preserve the historical explicit seeds."""
    if config.race_seed is None:
        return RaceSeedMetadata(None, "explicit-v1", config.race_control_seed,
                                config.passing.seed, config.background_traffic.seed)
    return RaceSeedMetadata(config.race_seed, SEED_VERSION,
                            *(derive_seed(config.race_seed, name) for name in STREAM_NAMES),
                            retirement=derive_seed(config.race_seed, "retirement"),
                            physics=derive_seed(config.race_seed, "physics"))
