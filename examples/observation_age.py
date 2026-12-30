"""Compare the latest visible sensor samples at the same simulation time."""

from async_benchmark.profile_loader import load_profile


def show_snapshot(profile_name: str) -> None:
    profile = load_profile(f"async_config/profiles/{profile_name}.yml")
    # A timestamp stands in for the sensor payload. The runtime schedules delivery.
    runtime = profile.create_runtime({name: lambda stream, ts: ts for name in profile.streams})
    try:
        runtime.reset(seed=0)
        for _ in range(55):  # 55 steps of 4 ms in both profiles
            runtime.tick()
        snapshot = runtime.read_snapshot(tuple(profile.streams))
    finally:
        runtime.close()

    print(f"{profile.name} at {snapshot['sim_ts'] * 1000:.0f} ms")
    print(f"{'Stream':32} {'Capture (ms)':>13} {'Available (ms)':>15} {'Age (ms)':>10}")
    for stream, sample in snapshot["packets"].items():
        packet = sample["packet"]
        if packet is None:
            print(f"{stream:32}   No sample available")
            continue
        capture = packet["capture_ts"] * 1000
        available = packet["available_ts"] * 1000
        print(f"{stream:32} {capture:13.1f} {available:15.1f} {sample['age_s'] * 1000:10.1f}")


if __name__ == "__main__":
    show_snapshot("manimux_zero_delay")
    print()
    show_snapshot("manimux_fixed_delay")
