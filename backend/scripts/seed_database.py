import argparse
import random

from datetime import date, datetime, time, timedelta

from sqlalchemy import select, func

from app.config import APP_ENV
from app.database import Base, engine, SessionLocal
from app.models import (
    Company,
    Job,
    Application,
    ApplicationEvent,
    FollowUp,
    ApplicationStatus,
    Priority,
)


RANDOM_SEED = 42

rng = random.Random(RANDOM_SEED)

# defining job categories
JOB_CATEGORIES = [
    ("Data Analyst", 30),
    ("Data Scientist", 25),
    ("AI Engineer", 20),
    ("Machine Learning Engineer", 15),
    ("Data Engineer", 10),
]


JOB_SKILLS = {
    "Data Analyst": [
        "SQL", "Excel", "Python", "Tableau", "Power BI"
    ],
    "Data Scientist": [
        "Python", "Statistics", "Machine Learning",
        "Scikit-learn", "SQL"
    ],
    "AI Engineer": [
        "Python", "LLMs", "RAG", "FastAPI", "LangGraph"
    ],
    "Machine Learning Engineer": [
        "Python", "PyTorch", "Docker", "MLOps", "AWS"
    ],
    "Data Engineer": [
        "SQL", "Python", "Spark", "Airflow", "Snowflake"
    ],
}


INDUSTRIES = [
    "Healthcare",
    "Retail",
    "Finance",
    "Technology",
    "Manufacturing",
    "Insurance",
    "Consulting",
]


LOCATIONS = [
    "Minneapolis, MN",
    "Saint Paul, MN",
    "Maple Grove, MN",
    "Plymouth, MN",
    "Minnetonka, MN",
    "Eden Prairie, MN",
    "Remote, USA",
]

# generating companies and jobs
def generate_companies(db):
    companies = []

    for i in range(1, 21):
        company = Company(
            name=f"CareerIQ Demo Company {i:02d}",
            industry=rng.choice(INDUSTRIES),
            website=f"https://example.com/company/{i}"
        )

        companies.append(company)

    db.add_all(companies)
    db.flush()

    return companies

def generate_jobs(db, companies, anchor):
    jobs = []

    categories = [
        category
        for category, count in JOB_CATEGORIES
        for _ in range(count)
    ]

    rng.shuffle(categories)

    for i, category in enumerate(categories, start=1):

        company = rng.choice(companies)

        seniority = rng.choice([
            "Associate",
            "Junior",
            "Entry-Level"
        ])

        skills = JOB_SKILLS[category]

        location = rng.choice(LOCATIONS)

        work_type = (
            "remote"
            if location == "Remote, USA"
            else rng.choice(["hybrid", "onsite"])
        )

        posted_at = anchor - timedelta(
            days=rng.randint(45, 90)
        )

        deadline = posted_at + timedelta(
            days=rng.randint(30, 90)
        )

        salary_min = rng.randrange(60000, 95001, 5000)
        salary_max = salary_min + rng.randrange(
            10000, 30001, 5000
        )

        description = (
            f"We are seeking a {seniority} {category}. "
            f"Required skills: {', '.join(skills[:3])}. "
            f"Preferred skills: {', '.join(skills[3:])}. "
            "Bachelor's or master's degree in a related field. "
            "Zero to two years of relevant experience."
        )

        job = Job(
            company_id=company.id,
            title=f"{seniority} {category}",
            category=category,
            description=description,
            location=location,
            work_type=work_type,
            employment_type="full-time",
            salary_min=salary_min,
            salary_max=salary_max,
            source=rng.choice([
                "LinkedIn",
                "Indeed",
                "Company Website"
            ]),
            job_url=f"https://example.com/jobs/{i}",
            posted_at=posted_at,
            deadline=deadline,
            is_active=deadline >= anchor,
            created_at=posted_at
        )

        # Simulate postings with missing salary information.
        if rng.random() < 0.15:
            job.salary_min = None
            job.salary_max = None

        jobs.append(job)

    db.add_all(jobs)
    db.flush()

    return jobs

# genrating application histories
def build_status_histories():

    S = ApplicationStatus

    paths = [
        ([S.APPLIED], 10),

        ([S.APPLIED, S.SCREENING], 6),

        ([S.APPLIED, S.SCREENING,
          S.ASSESSMENT], 6),

        ([S.APPLIED, S.SCREENING,
          S.ASSESSMENT, S.INTERVIEW], 10),

        ([S.APPLIED, S.SCREENING,
          S.ASSESSMENT, S.INTERVIEW,
          S.OFFER], 4),

        ([S.APPLIED, S.REJECTED], 3),

        ([S.APPLIED, S.SCREENING,
          S.REJECTED], 3),

        ([S.APPLIED, S.SCREENING,
          S.ASSESSMENT, S.REJECTED], 2),

        ([S.APPLIED, S.SCREENING,
          S.ASSESSMENT, S.INTERVIEW,
          S.REJECTED], 2),

        ([S.APPLIED, S.WITHDRAWN], 2),

        ([S.APPLIED, S.SCREENING,
          S.ASSESSMENT, S.INTERVIEW,
          S.OFFER, S.ACCEPTED], 2),
    ]

    histories = [
        path.copy()
        for path, count in paths
        for _ in range(count)
    ]

    rng.shuffle(histories)

    return histories

def generate_applications(db, jobs):

    histories = build_status_histories()

    selected_jobs = rng.sample(jobs, len(histories))

    applications = []

    for job, history in zip(selected_jobs, histories):

        applied_at = job.posted_at + timedelta(
            days=rng.randint(2, 7)
        )

        application = Application(
            job_id=job.id,
            status=history[-1],
            priority=rng.choice(list(Priority)),
            applied_at=applied_at,
            resume_version=f"{job.category} Resume v1",
            notes="Synthetic development application",
            created_at=applied_at
        )

        db.add(application)
        db.flush()

        event_at = applied_at
        old_status = None

        for index, status in enumerate(history):

            if index > 0:
                event_at += timedelta(
                    days=rng.randint(2, 5)
                )

            event = ApplicationEvent(
                application_id=application.id,
                old_status=old_status,
                new_status=status,
                event_at=event_at,
                source="synthetic",
                notes=f"Status changed to {status.value}"
            )

            db.add(event)

            old_status = status

        application.updated_at = event_at

        applications.append(application)

    db.flush()

    return applications

# generate follow-up reminders
def generate_follow_ups(db, applications, anchor):

    tasks = {
        ApplicationStatus.APPLIED:
            "Follow up on application",

        ApplicationStatus.SCREENING:
            "Follow up with recruiter",

        ApplicationStatus.ASSESSMENT:
            "Check assessment results",

        ApplicationStatus.INTERVIEW:
            "Prepare for interview or follow up",

        ApplicationStatus.OFFER:
            "Review offer and respond"
    }

    eligible = [
        application
        for application in applications
        if application.status in tasks
    ]

    selected = rng.sample(eligible, 15)

    follow_ups = []

    due_offsets = [
        -5, -4, -3, -2, -1,
        0, 0, 0,
        1, 3, 5, 7, 10,
        -4, -2
    ]

    for index, application in enumerate(selected):

        due_at = anchor + timedelta(
            days=due_offsets[index]
        )

        completed = index >= 13

        follow_up = FollowUp(
            application_id=application.id,
            task=tasks[application.status],
            due_at=due_at,
            completed=completed,
            completed_at=due_at if completed else None,
            created_at=application.updated_at,
            notes="Synthetic follow-up reminder"
        )

        follow_ups.append(follow_up)

    db.add_all(follow_ups)

    db.flush()

    return follow_ups

# main seeding function
def seed_database(as_of):

    if APP_ENV != "development":
        raise RuntimeError(
            "Seeding is only allowed in development."
        )

    rng.seed(RANDOM_SEED)

    anchor = datetime.combine(as_of, time.min)

    Base.metadata.create_all(bind=engine)

    with SessionLocal.begin() as db:

        models = [
            Company,
            Job,
            Application,
            ApplicationEvent,
            FollowUp
        ]

        # Prevent duplicate records and accidental overwrites.
        for model in models:

            count = db.scalar(
                select(func.count()).select_from(model)
            )

            if count > 0:
                raise RuntimeError(
                    "Database already contains records. "
                    "Seeding cancelled to protect existing data."
                )

        companies = generate_companies(db)

        jobs = generate_jobs(
            db, companies, anchor
        )

        applications = generate_applications(
            db, jobs
        )

        follow_ups = generate_follow_ups(
            db, applications, anchor
        )

        event_count = db.scalar(
            select(func.count()).select_from(
                ApplicationEvent
            )
        )

        counts = {
            "Companies": len(companies),
            "Jobs": len(jobs),
            "Applications": len(applications),
            "Application events": event_count,
            "Follow-ups": len(follow_ups)
        }

        expected = [20, 100, 50, 149, 15]

        if list(counts.values()) != expected:
            raise RuntimeError(
                f"Unexpected record counts: {counts}"
            )

    # Transaction successfully committed.
    print("\nCareerIQ synthetic data generated!")
    print("-" * 40)

    for name, count in counts.items():
        print(f"{name}: {count}")

    print("-" * 40)
    print(f"Total records: {sum(counts.values())}")
    print(f"Reference date: {as_of}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=date.today()
    )

    args = parser.parse_args()

    seed_database(args.as_of)