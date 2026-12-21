if __name__ == "__main__":
    from multiprocessing import freeze_support

    freeze_support()
    import sys
    if sys.argv[1:2] == ["--cal-worker"]:
        if len(sys.argv) != 4:
            raise SystemExit(2)
        from quant_terminal.discovery.alpha.runtime import coordinate, default_profile
        from quant_terminal.discovery.diagnosis.runtime import Diagnosis
        raise SystemExit(coordinate(Diagnosis(default_profile()), *sys.argv[2:]))
    if sys.argv[1:2] == ["--multi-worker"]:
        if len(sys.argv) != 4:
            raise SystemExit(2)
        from quant_terminal.discovery.alpha.runtime import coordinate, default_profile
        from quant_terminal.discovery.multi.runtime import Multi
        raise SystemExit(coordinate(Multi(default_profile()), *sys.argv[2:]))
    if sys.argv[1:2] == ["--alpha-worker"]:
        if len(sys.argv) != 4:
            raise SystemExit(2)
        from quant_terminal.discovery.alpha.runtime import Alpha, coordinate, default_profile
        raise SystemExit(coordinate(Alpha(default_profile()), *sys.argv[2:]))
    if sys.argv[1:2] == ["--night"]:
        if len(sys.argv) != 4:
            raise SystemExit(2)
        from quant_terminal.discovery.adaptive.runtime import Night, coordinate, default_profile
        raise SystemExit(coordinate(Night(default_profile()), *sys.argv[2:]))
    from quant_terminal.desktop import main

    raise SystemExit(main())
