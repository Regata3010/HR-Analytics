#!/usr/bin/env python3
"""
HR Employee Dataset Generator — Realistic Demographics Edition
Generates hr_employees.csv: one row per employee with full demographic profile.

Columns:
  emp_id, name, job_title, department_name, business_unit_name,
  gender, ethnicity, age, tenure_years, hire_date, salary_band,
  manager_id, employment_type, location, is_remote

Links to annotated_*.csv via rec_id (emp_id) and rec_name (name).
Output: tests/data/hr_employees.csv
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

random.seed(99)
np.random.seed(99)

OUT_DIR = Path(__file__).parent / "data"
OUT_DIR.mkdir(exist_ok=True)

# ── Org structure (mirrors generate_synthetic_data.py) ───────────────────────
BUSINESS_UNITS = [
    "Engineering", "Sales & Marketing", "People & Culture",
    "Finance & Strategy", "Operations", "Customer Success",
    "Legal & Compliance", "Product & Design",
]

DEPARTMENTS = {
    "Engineering":        ["Backend Engineering", "Frontend Engineering", "Data Engineering",
                           "DevOps & Infrastructure", "Security Engineering", "QA & Testing"],
    "Sales & Marketing":  ["Enterprise Sales", "SMB Sales", "Digital Marketing",
                           "Brand & Communications", "Revenue Operations"],
    "People & Culture":   ["Talent Acquisition", "HR Business Partners", "L&D",
                           "Total Rewards", "Employee Experience"],
    "Finance & Strategy": ["FP&A", "Accounting", "Corporate Strategy", "Investor Relations"],
    "Operations":         ["Supply Chain", "Procurement", "Facilities", "Business Operations"],
    "Customer Success":   ["Customer Onboarding", "Account Management",
                           "Technical Support", "Customer Insights"],
    "Legal & Compliance": ["Legal Counsel", "Regulatory Affairs", "Risk & Compliance"],
    "Product & Design":   ["Product Management", "UX Research", "UI Design", "Product Analytics"],
}

JOB_TITLES = {
    "Engineering":        ["Software Engineer", "Senior Software Engineer", "Staff Engineer",
                           "Principal Engineer", "Engineering Manager", "VP Engineering",
                           "Data Engineer", "ML Engineer", "Site Reliability Engineer"],
    "Sales & Marketing":  ["Account Executive", "Senior AE", "Sales Manager",
                           "Marketing Manager", "Content Strategist", "Demand Gen Manager",
                           "VP Sales", "SDR", "Field Marketing Manager"],
    "People & Culture":   ["HR Business Partner", "Recruiter", "Senior Recruiter",
                           "L&D Specialist", "Compensation Analyst", "People Operations Manager",
                           "Chief People Officer"],
    "Finance & Strategy": ["Financial Analyst", "Senior Financial Analyst", "Controller",
                           "FP&A Manager", "CFO", "Strategy Manager"],
    "Operations":         ["Operations Analyst", "Supply Chain Manager", "Procurement Manager",
                           "Operations Director", "Facilities Manager"],
    "Customer Success":   ["Customer Success Manager", "Senior CSM", "Technical Support Engineer",
                           "Onboarding Specialist", "VP Customer Success"],
    "Legal & Compliance": ["Legal Counsel", "Senior Counsel", "Compliance Officer",
                           "Risk Manager", "General Counsel"],
    "Product & Design":   ["Product Manager", "Senior PM", "Principal PM",
                           "UX Researcher", "UX Designer", "Head of Design", "VP Product"],
}

FIRST_NAMES = [
    "James", "Emma", "Oliver", "Ava", "Noah", "Sophia", "Liam", "Isabella",
    "Ethan", "Mia", "Aiden", "Charlotte", "Lucas", "Amelia", "Mason",
    "Harper", "Logan", "Evelyn", "Alexander", "Abigail", "Elijah", "Emily",
    "Jayden", "Elizabeth", "Ryan", "Sofia", "Daniel", "Madison", "Michael",
    "Chloe", "Benjamin", "Ella", "Samuel", "Grace", "Joseph", "Scarlett",
    "David", "Lily", "Carter", "Hannah", "Wyatt", "Aria", "Julian", "Riley",
    "Priya", "Rahul", "Aisha", "Mohammed", "Yuki", "Chen", "Jin", "Fatima",
    "Carlos", "Maria", "Luca", "Giulia", "Sven", "Ingrid", "Kwame", "Amara",
    "Tariq", "Nadia", "Hiroshi", "Keiko", "Andile", "Zara", "Ivan", "Natasha",
    "Felipe", "Isabela", "Kai", "Mele", "Dmitri", "Anya", "Jamal", "Aaliyah",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Wilson", "Martinez", "Anderson", "Taylor", "Thomas", "Jackson",
    "White", "Harris", "Thompson", "Young", "Allen", "King", "Wright",
    "Scott", "Green", "Baker", "Adams", "Nelson", "Hill", "Ramirez",
    "Campbell", "Mitchell", "Roberts", "Carter", "Phillips", "Evans",
    "Turner", "Torres", "Parker", "Collins", "Edwards", "Stewart",
    "Patel", "Kumar", "Singh", "Zhang", "Wang", "Chen", "Kim", "Park",
    "Okafor", "Diallo", "Mensah", "Nakamura", "Santos", "Ferreira",
    "Nguyen", "Tran", "Johansson", "Lindqvist", "Müller", "Fischer",
    "Rossi", "Bianchi", "Dubois", "Laurent", "Osei", "Asante",
]

# ── Demographics ──────────────────────────────────────────────────────────────
GENDERS     = ["Male", "Female", "Non-binary"]
GENDER_W    = [0.47, 0.47, 0.06]

ETHNICITIES = [
    "White / Caucasian",
    "Asian",
    "Black / African American",
    "Hispanic / Latino",
    "Middle Eastern",
    "Mixed / Other",
]
ETHNICITY_W = [0.52, 0.18, 0.12, 0.10, 0.04, 0.04]

EMPLOYMENT_TYPES = ["Full-time", "Full-time", "Full-time", "Part-time", "Contractor"]
LOCATIONS = [
    "New York", "San Francisco", "London", "Austin", "Chicago",
    "Toronto", "Sydney", "Berlin", "Singapore", "Remote",
]

# Salary band by title seniority keyword
SALARY_BAND_MAP = {
    "VP":        "L7",
    "Chief":     "L7",
    "Head of":   "L6",
    "Director":  "L6",
    "Principal": "L5",
    "Staff":     "L5",
    "Senior":    "L4",
    "Manager":   "L4",
    "Lead":      "L4",
}

def salary_band(title: str) -> str:
    for kw, band in SALARY_BAND_MAP.items():
        if kw in title:
            return band
    return random.choice(["L2", "L3"])

def hire_date_from_tenure(tenure_years: float) -> str:
    base = datetime(2025, 1, 1)
    return (base - timedelta(days=int(tenure_years * 365))).strftime("%Y-%m-%d")


def generate_employees(n: int = 500) -> pd.DataFrame:
    bu_choices = random.choices(BUSINESS_UNITS, k=n)
    records = []
    seen_names: set[str] = set()
    emp_ids = [f"EMP{i+1:04d}" for i in range(n)]

    for i in range(n):
        bu   = bu_choices[i]
        dept = random.choice(DEPARTMENTS[bu])
        title = random.choice(JOB_TITLES[bu])

        # Unique name
        for _ in range(20):
            fname = random.choice(FIRST_NAMES)
            lname = random.choice(LAST_NAMES)
            full  = f"{fname} {lname}"
            if full not in seen_names:
                seen_names.add(full)
                break

        gender    = random.choices(GENDERS, weights=GENDER_W, k=1)[0]
        ethnicity = random.choices(ETHNICITIES, weights=ETHNICITY_W, k=1)[0]
        age       = int(np.clip(np.random.normal(35, 9), 22, 62))
        # Tenure: right-skewed (most employees < 5 years, a few veterans)
        tenure    = round(max(0.1, np.random.exponential(3.5)), 1)
        band      = salary_band(title)
        emp_type  = random.choices(EMPLOYMENT_TYPES, k=1)[0]
        location  = random.choice(LOCATIONS)
        is_remote = location == "Remote" or random.random() < 0.20

        # Manager: assign one of the earlier employees as manager (skip first 10 who are leaders)
        if i < 10:
            manager_id = ""
        else:
            manager_id = random.choice(emp_ids[: min(i, 50)])

        records.append({
            "emp_id":             emp_ids[i],
            "name":               full,
            "job_title":          title,
            "department_name":    dept,
            "business_unit_name": bu,
            "gender":             gender,
            "ethnicity":          ethnicity,
            "age":                age,
            "tenure_years":       tenure,
            "hire_date":          hire_date_from_tenure(tenure),
            "salary_band":        band,
            "employment_type":    emp_type,
            "location":           location,
            "is_remote":          is_remote,
            "manager_id":         manager_id,
        })

    return pd.DataFrame(records)


def main():
    print("Generating hr_employees.csv (500 employees)...")
    df = generate_employees(500)
    out_path = OUT_DIR / "hr_employees.csv"
    df.to_csv(out_path, index=False)

    print(f"\nSaved: {out_path}  ({out_path.stat().st_size / 1024:.1f} KB)")
    print(f"Shape: {df.shape[0]} rows × {df.shape[1]} columns")
    print(f"\nColumns: {list(df.columns)}")
    print(f"\nGender distribution:\n{df['gender'].value_counts().to_string()}")
    print(f"\nEthnicity distribution:\n{df['ethnicity'].value_counts().to_string()}")
    print(f"\nSalary band distribution:\n{df['salary_band'].value_counts().sort_index().to_string()}")
    print(f"\nAvg tenure: {df['tenure_years'].mean():.1f} years  |  Age range: {df['age'].min()}–{df['age'].max()}")
    print(f"\nSample rows:")
    print(df[["emp_id", "name", "job_title", "gender", "ethnicity", "age", "tenure_years", "salary_band"]].head(5).to_string(index=False))


if __name__ == "__main__":
    main()
