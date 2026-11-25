Frozen CPU benchmark workload

The included champion.pkl is a locally generated trusted development genome (seed 143, original 50-generation Spielberg condition, genome 2099). It is only a benchmark workload. Training starts fresh populations and never seeds from this file. Do not replace it with an untrusted pickle.

The benchmark runs real environment/controller updates for repeated 180-s simulated segments, without rendering or recording full trajectories. A five-second simulated warm-up is excluded. All workers start measured work together after startup. Compare total physics steps per wall second rather than worker count alone. It is not a study convergence benchmark.
