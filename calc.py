def calculate_bmr(sex: str, age: int, height_cm: float, weight_kg: float, body_fat_pct: float = None) -> dict:
    """
    Calculate Basal Metabolic Rate (BMR).

    Uses:
    - Mifflin–St Jeor (MSJ) if body fat % is not provided
    - Cunningham (FFM-based) if body fat % is provided

    Parameters
    ----------
    sex : str
        "male" or "female"
    age : int
        Age in years
    height_cm : float
        Height in centimetres
    weight_kg : float
        Weight in kilograms
    body_fat_pct : float, optional
        Body fat percentage (5–60). If given, Cunningham formula is used.

    Returns
    -------
    dict with:
        - "bmr": int, daily kcal
        - "method": str, "msj" or "cunningham"
    """

    sex = sex.lower()
    if sex not in ["male", "female"]:
        raise ValueError("sex must be 'male' or 'female'")

    # If body fat % is provided and valid → use Cunningham
    if body_fat_pct is not None:
        if not (5 <= body_fat_pct <= 60):
            raise ValueError("body_fat_pct must be between 5 and 60")
        ffm = weight_kg * (1 - body_fat_pct / 100)  # fat-free mass in kg
        bmr = 500 + 22 * ffm
        method = "cunningham"
    else:
        # Otherwise → use Mifflin–St Jeor
        if sex == "male":
            bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
        else:
            bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161
        method = "msj"

    return {"bmr": int(round(bmr)), "method": method}

if __name__ == "__main__":
    print(calculate_bmr("male", 30, 180, 75))  
    print(calculate_bmr("female", 28, 164, 60))  
    print(calculate_bmr("male", 30, 180, 75, body_fat_pct=15))  
    print(calculate_bmr("female", 28, 164, 60, body_fat_pct=25))  



