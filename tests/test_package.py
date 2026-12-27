def test_package_import() -> None:
    import battery_dynamics

    assert battery_dynamics.__name__ == "battery_dynamics"
