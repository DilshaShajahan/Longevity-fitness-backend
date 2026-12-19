"""Single source of truth for accepted measurement ranges (API validation + DB constraints)."""

WEIGHT_KG = (20, 500)
HEIGHT_CM = (50, 260)
BODY_FAT_PERCENT = (2, 70)
MUSCLE_MASS_KG_MIN_EXCLUSIVE = 0  # must be > 0 and <= body weight
