from dataclasses import dataclass


@dataclass
class Job:
    job_id: int
    system_id: int
    condition: JobCondition
    payload: str

    @classmethod
    def create(
            cls,
            job_id: int,
            system_id: int,
            condition: JobCondition,
            star: Star,
            integrator: IntegratorConfig,
            planets: list,
            perturber,
    ):
        payload = build_job(
            job_id=job_id,
            system_id=system_id,
            condition=condition.value,
            star=star,
            integrator=integrator,
            planets=planets,
            perturber=perturber,
        )

        return cls(
            job_id=job_id,
            system_id=system_id,
            condition=condition,
            payload=payload,
        )




