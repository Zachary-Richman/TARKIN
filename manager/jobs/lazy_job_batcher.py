from config.config import JobCondition, Star, IntegratorConfig


def generate_system_batches(first_sys_id: int, total_systems: int, star: Star, integrator: IntegratorConfig):
    """
    Lazily generate planetary system batches
    Generates the job pair tambien
    :param first_sys_id:
    :param total_systems:
    :param star:
    :param integrator:
    :return:
    """


    last_sys_id = first_sys_id + total_systems

    for id in range(first_sys_id, last_sys_id):
        system = GenerateSystem(id).run()

        control_job_id = (system_id - 1) * 2 + 1  # jump by two
        perturb_job_id = control_job_id + 1

        control_payload = build_job(
            job_id=control_job_id,
            system_id=id,
            condition=JobCondition.CONDITION_CONTROL.value,
            star=star,
            integrator=integrator,
            planets=system.planets,
            perturber=system.perturber,
        )

        perturber_payload = build_job(
            job_id=control_job_id,
            system_id=id,
            condition=JobCondition.CONDITION_PERTURBED.value,
            star=star,
            integrator=integrator,
            planets=system.planets,
            perturber={},
        )

        yield [
            SimulationJob(
                job_id=control_job_id,
                system_id=system_id,
                condition=JobCondition.CONDITION_CONTROL,
                payload=control_payload,
            ),
            SimulationJob(
                job_id=perturb_job_id,
                system_id=system_id,
                condition=JobCondition.CONDITION_PERTURBED,
                payload=perturber_payload,
            ),
        ]

"""
some notes on yield, as I learn it here:
this is not a static function, yield preserves its state, 
and upon every function call we are iterating by one
call one returns (through yield) id 1 & 2 in system 1, then its id 3 & 4 in system 2
minimizes the value confusion passed in, only returns whats needed
"""