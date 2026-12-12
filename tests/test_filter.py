from datetime import date
from pathlib import Path

import yaml

from scanner.filter import date_fit, find_ranges, screen

RULES = yaml.safe_load((Path(__file__).resolve().parents[1] / "profile" / "rules.yaml").read_text())


def _job(**overrides):
    base = {
        "source": "linkedin",
        "external_id": "1",
        "title": "Front Office Intern",
        "company": "Marriott International",
        "location": "Kuala Lumpur",
        "url": "https://example.com/job",
        "posted_at": "2026-12-01",
        "description": "Support the front desk.",
        "employment_type": "",
    }
    base.update(overrides)
    return base


def test_hotel_internship_in_kl_is_kept():
    kept = screen(_job(), RULES)
    assert kept is not None
    assert kept["category"] == "hotel"
    assert kept["date_fit"] == "unspecified"
    assert kept["location_note"] == ""
    assert "Marriott" in kept["reason"]


def test_ota_any_role_is_kept():
    kept = screen(
        _job(title="Software Engineer Intern", company="Agoda", description="Build search tools."),
        RULES,
    )
    assert kept is not None
    assert kept["category"] == "ota"


def test_tiktok_travel_is_kept_and_other_tiktok_is_not():
    kept = screen(
        _job(
            title="Local Services Intern",
            company="TikTok",
            description="Support the local services team for hotels and travel merchants.",
        ),
        RULES,
    )
    assert kept is not None
    assert kept["category"] == "tiktok"

    rejected = screen(
        _job(title="Software Engineer Intern", company="TikTok", description="Ranking models."),
        RULES,
    )
    assert rejected is None


def test_international_is_not_an_internship_word():
    rejected = screen(
        _job(title="International Relations Officer", company="Hilton Kuala Lumpur"),
        RULES,
    )
    assert rejected is None


def test_management_trainee_without_intern_is_dropped():
    rejected = screen(
        _job(title="Management Trainee", company="Hyatt Regency Kuala Lumpur", description="Full-time graduate program."),
        RULES,
    )
    assert rejected is None


def test_full_time_hotel_job_is_dropped():
    assert screen(_job(title="Front Office Supervisor", description="Permanent role."), RULES) is None


def test_full_time_role_that_only_asks_for_past_internship_experience_is_dropped():
    rejected = screen(
        _job(
            title="Rising Fans - Leader in Training",
            company="Mandarin Oriental",
            employment_type="Full time",
            description="Minimum 3 – 6 months’ internship experience in Food & Beverage.",
        ),
        RULES,
    )
    assert rejected is None


def test_industrial_training_counts():
    kept = screen(_job(title="Industrial Training - Rooms Division", company="Shangri-La Kuala Lumpur"), RULES)
    assert kept is not None
    assert kept["category"] == "hotel"


def test_penang_is_dropped_even_for_a_hotel():
    assert screen(_job(location="Bukit Mertajam, Pulau Pinang"), RULES) is None


def test_kl_and_penang_together_stays():
    kept = screen(_job(location="Kuala Lumpur / Penang"), RULES)
    assert kept is not None


def test_empty_location_is_flagged_when_the_employer_matches():
    kept = screen(_job(location="", description="Join the front office team."), RULES)
    assert kept is not None
    assert kept["location_note"] == "地点未标明"


def test_empty_location_that_names_penang_in_the_text_is_dropped():
    rejected = screen(
        _job(location="", description="This internship is based in Penang only."),
        RULES,
    )
    assert rejected is None


def test_kl_ota_offices_are_kept_and_companies_without_one_are_not():
    for company in ("AirAsia MOVE", "Wego", "Qunar"):
        kept = screen(_job(title="Marketing Intern", company=company), RULES)
        assert kept is not None
        assert kept["category"] == "ota"
    for company in ("Expedia Group", "Airbnb", "Tiket.com", "Tripadvisor", "Hostelworld"):
        assert screen(_job(title="Marketing Intern", company=company), RULES) is None


def test_kl_cruise_tourism_events_and_exhibitions_are_kept():
    cases = (
        ("StarDream Cruises", "cruise", "邮轮"),
        ("Resorts World Cruises", "cruise", "邮轮"),
        ("JTB Malaysia", "tourism", "旅游"),
        ("Club Med", "tourism", "旅游"),
        ("Badminton World Federation", "events", "赛事"),
        ("IMG", "events", "赛事"),
        ("Informa Markets Malaysia", "exhibition", "会展"),
        ("Pacific World", "exhibition", "会展"),
    )
    for company, category, label in cases:
        kept = screen(_job(title="Marketing Intern", company=company), RULES)
        assert kept is not None
        assert kept["category"] == category
        assert kept["reason"].startswith(label)


def test_cruise_and_exhibition_names_do_not_match_lookalikes():
    for company in ("Imaging Solutions", "Pico de Gallo", "Costa Coffee"):
        assert screen(_job(title="Marketing Intern", company=company), RULES) is None
    resort = screen(_job(title="Front Office Intern", company="Resorts World Awana"), RULES)
    assert resort is not None
    assert resort["category"] == "hotel"
    assert screen(_job(title="Chef Intern", company="Club Med"), RULES) is None


def test_malaysia_cruise_and_exhibition_employers_stay_without_opening_a_new_region():
    kept = screen(_job(title="Sales Intern", company="Royal Caribbean", location="Petaling Jaya"), RULES)
    assert kept is not None
    assert kept["category"] == "cruise"
    johor = screen(_job(title="Marketing Intern", company="Legoland Malaysia", location="Iskandar Puteri, Johor"), RULES)
    assert johor is not None
    assert johor["category"] == "exhibition"
    kingsmen = screen(_job(title="Project Intern", company="Kingsmen", location="Seri Kembangan"), RULES)
    assert kingsmen is not None
    assert screen(_job(title="Marketing Intern", company="Costa Coffee", location="Kuala Lumpur"), RULES) is None
    assert screen(_job(title="Operations Intern", company="MSC Malaysia", location="Kuala Lumpur"), RULES) is None
    assert screen(_job(title="Sales Intern", company="Royal Caribbean", location="Singapore"), RULES) is None
    assert screen(_job(title="Front Office Intern", company="Marriott", location="Johor Bahru"), RULES) is None


def test_trainee_and_attachment_titles_are_kept_and_management_trainee_is_not():
    trainee = screen(
        _job(title="Front Office Trainee", company="Marriott", employment_type="Full time"),
        RULES,
    )
    assert trainee is not None
    attachment = screen(_job(title="Industrial Attachment - Rooms", company="Hyatt"), RULES)
    assert attachment is not None
    assert screen(_job(title="Management Trainee", company="Marriott"), RULES) is None
    assert (
        screen(
            _job(title="Marketing Executive", company="Marriott", description="See the attachment for details."),
            RULES,
        )
        is None
    )


def test_malaysia_wide_ota_role_is_kept():
    kept = screen(
        _job(title="Marketing Intern", company="Klook", location="Malaysia", description="Remote within Malaysia."),
        RULES,
    )
    assert kept is not None
    assert kept["category"] == "ota"


def test_other_malaysian_city_is_dropped():
    assert screen(_job(location="Ipoh, Perak"), RULES) is None


def test_hotel_mention_in_the_description_only_is_not_enough():
    rejected = screen(
        _job(
            title="Marketing Intern",
            company="Acme Sdn Bhd",
            description="You will pitch campaigns to hotels.",
        ),
        RULES,
    )
    assert rejected is None


def test_brand_mentioned_only_as_a_client_is_not_enough():
    rejected = screen(
        _job(
            title="Marketing Intern",
            company="Private Advertiser",
            description="Deal with brands such as Zus Coffee, Uniqlo, Hilton.",
        ),
        RULES,
    )
    assert rejected is None


def test_hospitality_in_a_car_dealer_title_is_not_enough():
    rejected = screen(
        _job(
            title="Internship - Customer Service/Hospitality",
            company="Auto Bavaria",
            description="Certificate in Customer Service/Hospitality.",
        ),
        RULES,
    )
    assert rejected is None


def test_food_and_beverage_role_at_a_luxury_hotel_is_dropped():
    assert (
        screen(
            _job(title="Food & Beverage Intern", company="Hyatt Regency Kuala Lumpur"),
            RULES,
        )
        is None
    )


def test_baker_and_mixed_kitchen_titles_are_dropped():
    assert screen(_job(title="Internship Baker/Pastry Chef", company="Wyndham Grand Bangsar"), RULES) is None
    assert (
        screen(
            _job(
                title="Hotel Internship - Front Office/F&B/Kitchen - The Chow Kit Hotel (KL)",
                company="OHG Services",
            ),
            RULES,
        )
        is None
    )


def test_front_office_that_mentions_the_restaurant_in_the_description_stays():
    kept = screen(
        _job(
            title="Front Office Intern",
            company="Marriott International",
            description="Coordinate with the food and beverage outlets when a guest asks.",
        ),
        RULES,
    )
    assert kept is not None


def test_genting_as_a_place_name_in_another_companys_title_is_dropped():
    rejected = screen(
        _job(
            title="Internship Trainee (KL/Selangor/JB/Genting)",
            company="China State Construction Engineering",
        ),
        RULES,
    )
    assert rejected is None
    kept = screen(_job(title="Internship - Digital Platform", company="Genting Malaysia Berhad"), RULES)
    assert kept is not None
    assert screen(_job(title="Admin / HR Internship", company="Genting Plantations Berhad"), RULES) is None
    assert screen(_job(title="Internship - Secretarial", company="Genting Berhad"), RULES) is None


def test_short_stay_operator_is_kept():
    kept = screen(
        _job(
            title="Guest Support Intern (Hospitality / Short-Stay)",
            company="The Stay Hub Living",
            description="Look after guest stays.",
        ),
        RULES,
    )
    assert kept is not None
    assert kept["category"] == "hotel"


def test_date_range_outside_the_window_is_dropped():
    rejected = screen(
        _job(description="Internship period: 1 November 2026 - 31 December 2026."),
        RULES,
    )
    assert rejected is None


def test_date_range_that_overlaps_is_kept():
    kept = screen(_job(description="From 1 June 2027 to 31 August 2027."), RULES)
    assert kept is not None
    assert kept["date_fit"] == "overlap"


def test_start_plus_duration_after_the_window_is_dropped():
    rejected = screen(_job(description="Starting 1 August 2027 for 6 months."), RULES)
    assert rejected is None


def test_unspecified_dates_stay():
    assert date_fit("Join us as soon as you can.") == "unspecified"


def test_month_range_uses_the_whole_end_month():
    ranges = find_ranges("January 2027 - July 2027")
    assert ranges == [(date(2027, 1, 1), date(2027, 7, 31))]
    assert date_fit("January 2027 - July 2027") == "overlap"


def test_malaysian_numeric_dates():
    ranges = find_ranges("01/02/2027 - 30/06/2027")
    assert ranges == [(date(2027, 2, 1), date(2027, 6, 30))]


def test_intake_month_without_an_end_is_not_a_range():
    assert find_ranges("February/March 2027 intake") == []
    assert date_fit("February/March 2027 intake") == "unspecified"


def test_source_internship_tag_counts_when_the_title_does_not_say_intern():
    kept = screen(
        _job(title="Rooms Division", company="Hilton Kuala Lumpur", employment_type="internship"),
        RULES,
    )
    assert kept is not None
