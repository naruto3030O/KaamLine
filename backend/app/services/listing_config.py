"""Tunable numbers for the listing check (README_A 1.6). Keep rules in code, numbers here."""

# Usual daily wage (rupees) per work type. DEMO VALUES, invented for the prototype: replace with local data.
USUAL_DAILY_WAGE = {
    "farm": 350, "construction": 500, "factory": 450, "shop": 400, "delivery": 500, "driving": 600,
    "electrical": 650, "plumbing": 600, "tailoring": 450, "domestic": 350, "other": 400,
}
WAGE_MULTIPLIER_LIMIT = 2          # more than this times the usual wage is suspicious

POINTS = {"money": 70, "contact": 30, "wage": 30, "vague": 20, "unverified": 10, "duplicate": 25}
PUBLISH_BELOW = 30                 # score under this: publish
REJECT_AT = 60                     # score at or above this: reject; in between: admin review
MAX_SCORE = 100
# Short, common sentences ("Help masons on a house build.") are not evidence of copying. Only longer texts count.
DUPLICATE_MIN_CHARS = 60
