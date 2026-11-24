"""Curated questionnaire options for Indian students.

These lists are indicative convenience lists, not official government classifications.
Administrators can extend the underlying database records through the admin API.
"""

from __future__ import annotations

STATES_AND_UTS = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat",
    "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh",
    "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan",
    "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu",
    "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
]

# Indicative list — availability and syllabus details differ by state and year.
EDUCATION_BOARDS = [
    "CBSE", "ICSE", "State Board", "IB", "Cambridge", "Other",
]

SCHOOL_TYPES = ["Government", "Private", "Aided", "Other", "Prefer not to say"]

# Indicative convenience lists. Students may leave these unanswered.
SUBJECTS = [
    "Mathematics", "Science", "Physics", "Chemistry", "Biology",
    "Computer Science", "Commerce", "Accountancy", "Economics",
    "History", "Political Science", "Geography", "English",
    "Social Science", "Vocational subject", "Other",
]

STREAMS = [
    "Science", "Commerce", "Arts / Humanities", "Vocational / Skill-based", "Not sure yet",
]

CAREER_GOALS = [
    "Explore my options", "Choose a higher education route", "Build job-ready skills",
    "Prepare for a specific career", "Start a practical or skill-based route", "Not sure yet",
]

INTERESTS = [
    "Computers and Technology", "Mathematics", "Science", "Business", "Finance",
    "Art and Design", "Healthcare", "Biology", "Engineering", "Agriculture",
    "Teaching", "Government Services", "Sports", "Communication", "Entrepreneurship",
    "Creative activities", "Social services", "Skilled trades",
]

STRENGTHS = [
    "Problem-solving", "Creativity", "Communication", "Logical thinking", "Leadership",
    "Analytical thinking", "Practical skills", "Teamwork", "Decision-making",
]

SKILLS = [
    "Computer basics", "Programming", "Mathematics", "Problem-solving", "Logical thinking", "Database knowledge",
    "Web development", "Communication", "Presentation", "Teamwork", "Leadership",
    "Basic accounting", "Business communication", "Digital marketing", "Design thinking",
    "Drawing", "Photography", "Video editing", "Biology fundamentals", "Laboratory skills",
    "Patient care basics", "Electrical safety", "Mechanical basics", "Farming basics",
    "Teaching fundamentals", "Public speaking", "Sports coaching", "Event organisation",
    "Time management", "Research", "Data analysis", "English communication",
]

LEARNING_PREFERENCES = [
    {"value": "practical", "label": "Hands-on and practical", "description": "I learn best by doing projects and activities."},
    {"value": "theoretical", "label": "Concepts and theory", "description": "I like understanding concepts deeply first."},
    {"value": "mixed", "label": "A mix of both", "description": "I enjoy both concepts and practical work."},
]

HIGHER_EDUCATION_INTEREST = ["Yes", "No", "Not sure yet"]

STUDY_DURATIONS = ["Less than 1 year", "1-2 years", "2-3 years", "3-4 years", "4+ years"]

BUDGET_PREFERENCES = ["Low cost", "Moderate", "Flexible", "Prefer not to say"]

STUDY_LOCATIONS = ["Near my home", "Within my state", "Anywhere in India", "Open to online learning"]

RELOCATE_OPTIONS = ["Yes", "No", "Maybe"]

LANGUAGES = ["English", "Hindi", "Tamil", "Telugu", "Bengali", "Marathi", "Kannada", "Malayalam", "Other"]

SOURCE_NOTE = (
    "Indicative catalogue entry. Verify current eligibility, availability and admission rules "
    "with the concerned board, institution or official portal before making a decision."
)

OFFICIAL_REFERENCES = {
    "general": "https://education.gov.in/",
    "ncert": "https://ncert.nic.in/",
    "skill_india": "https://www.skillindia.gov.in/",
    "nsdc": "https://nsdcindia.org/",
}


def options_payload() -> dict:
    return {
        "states": STATES_AND_UTS,
        "boards": EDUCATION_BOARDS,
        "school_types": SCHOOL_TYPES,
        "subjects": SUBJECTS,
        "streams": STREAMS,
        "career_goals": CAREER_GOALS,
        "interests": INTERESTS,
        "strengths": STRENGTHS,
        "skills": SKILLS,
        "learning_preferences": LEARNING_PREFERENCES,
        "higher_education_interest": HIGHER_EDUCATION_INTEREST,
        "study_durations": STUDY_DURATIONS,
        "budget_preferences": BUDGET_PREFERENCES,
        "study_locations": STUDY_LOCATIONS,
        "relocate_options": RELOCATE_OPTIONS,
        "languages": LANGUAGES,
        "source_note": SOURCE_NOTE,
        "official_references": OFFICIAL_REFERENCES,
    }
