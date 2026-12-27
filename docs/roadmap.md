# Research roadmap

The current milestone implements short synthetic experiments and checks compatibility.

1. **Simulation and synthetic data.** Evaluate established simulators and
   compatible cell parameters. Define input profiles, units and current signs.
   Check voltage cutoffs and sampling against solver output before generating
   reusable trajectories. Record provenance for each trajectory.
2. **Controlled Neural ODEs.** Investigate how well learned dynamics reproduce
   trajectories under held-out input profiles.
3. **Optimal control.** Explore whether the learned dynamics support model
   predictive control under physical constraints.
4. **Possible applications.** Consider EV charging and fleet scheduling if
   earlier results justify them.

Only the first research stage is in near-term scope. Model, chemistry,
parameter set and validation methodology remain open.
