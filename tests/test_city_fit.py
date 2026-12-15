from pathlib import Path

import yaml

from scanner.city_fit import screen_city, search_input
from scanner.filter import screen

CITY = yaml.safe_load((Path(__file__).resolve().parents[1] / "profile" / "city_linkedin.yaml").read_text())
KL = yaml.safe_load((Path(__file__).resolve().parents[1] / "profile" / "rules.yaml").read_text())


def _job(**overrides):
    base = {
        "source": "linkedin",
        "title": "前台实习生",
        "company": "上海外滩万象酒店",
        "location": "Shanghai, China",
        "url": "https://example.com/job",
        "posted_at": "2026-12-01",
        "description": "协助前台接待。",
        "employment_type": "Full-time",
        "industries": "",
    }
    base.update(overrides)
    return base


def test_search_uses_city_ids_and_not_the_employer_list():
    payload = search_input(CITY, 30)
    assert payload["geoIds"] == ["102772228", "106750182"]
    assert payload["queries"] == ["实习", "internship"]
    assert "jobType" not in payload
    assert "companies" not in payload
    assert payload["datePostedSeconds"] == 30 * 86_400


def test_hotel_intern_in_shanghai_is_kept_without_a_brand_list():
    kept = screen_city(_job(company="上海外滩万象酒店"), CITY)
    assert kept is not None
    assert kept["city"] == "上海"
    assert kept["direction"] == "酒店"


def test_opaque_company_is_kept_when_linkedin_says_hospitality():
    kept = screen_city(
        _job(
            title="Marketing Intern",
            company="Huazhu",
            location="Nanshan, Shenzhen, Guangdong, China",
            description="Support the brand team.",
            industries="Hospitality",
        ),
        CITY,
    )
    assert kept is not None
    assert kept["city"] == "深圳"
    assert kept["direction"] == "酒店"


def test_bank_intern_is_dropped():
    assert screen_city(_job(title="营销实习生", company="某银行", description="学习信贷业务。"), CITY) is None


def test_food_title_at_a_hotel_is_dropped():
    assert screen_city(_job(title="中餐厨师实习生"), CITY) is None


def test_management_trainee_is_dropped():
    assert screen_city(_job(title="Management Trainee Intern", company="上海某某酒店"), CITY) is None
    assert screen_city(_job(title="酒店管培生"), CITY) is None


def test_full_time_role_that_only_mentions_internship_experience_is_dropped():
    assert (
        screen_city(
            _job(title="Marketing Executive", company="上海某某酒店", description="需要有实习经历。"),
            CITY,
        )
        is None
    )


def test_beijing_posting_is_dropped():
    assert screen_city(_job(location="Beijing, China"), CITY) is None


def test_dates_outside_the_internship_window_are_dropped():
    assert (
        screen_city(
            _job(description="Internship period: 1 June 2026 to 31 August 2026."),
            CITY,
        )
        is None
    )


def test_cruise_and_exhibition_get_their_own_direction():
    cruise = screen_city(_job(title="市场营销实习生", company="某某邮轮", description="船上市场支持。"), CITY)
    show = screen_city(_job(title="会展实习生", company="某公司", description="协助展会执行。"), CITY)
    assert cruise is not None and cruise["direction"] == "邮轮"
    assert show is not None and show["direction"] == "会展"


def test_resort_stays_a_hotel_when_the_description_mentions_tourism():
    kept = screen_city(
        _job(
            title="实习生,消费者营销",
            company="上海迪士尼度假区",
            description="负责旅游产品的消费者沟通。",
            industries="Leisure, Travel & Tourism",
        ),
        CITY,
    )
    assert kept is not None
    assert kept["direction"] == "酒店"


def test_hospitality_arrangements_in_a_car_company_does_not_count():
    assert (
        screen_city(
            _job(
                title="CEO Office Assistant Intern",
                company="大连保时捷中心",
                description="Prepare travel agendas and hospitality arrangements for the office.",
                industries="Machinery Manufacturing",
            ),
            CITY,
        )
        is None
    )


def test_mentioning_an_exhibition_or_booking_hotels_does_not_count():
    assert (
        screen_city(
            _job(title="贸易营销实习生", company="某石化集团", description="参与展会活动的策划与执行。"),
            CITY,
        )
        is None
    )
    assert (
        screen_city(
            _job(title="行政实习生", company="某信息科技有限公司", description="负责境内外机票酒店预订。"),
            CITY,
        )
        is None
    )


def test_exhibition_company_is_kept_from_its_name():
    kept = screen_city(_job(title="审计实习生", company="上海泰众会展服务有限公司", description="整理凭证。"), CITY)
    assert kept is not None
    assert kept["direction"] == "会展"


def test_willing_to_travel_does_not_make_a_bank_job_fit():
    assert (
        screen_city(
            _job(title="财务实习生", company="某银行", description="The role may require you to travel."),
            CITY,
        )
        is None
    )


def test_travel_industry_internship_is_kept():
    kept = screen_city(
        _job(
            title="Intern",
            company="Example Travel",
            description="Support daily operations.",
            industries="Travel Arrangements",
        ),
        CITY,
    )
    assert kept is not None
    assert kept["direction"] == "旅游"


def test_city_rules_do_not_change_the_kuala_lumpur_screen():
    kept = screen(
        {
            "title": "Front Office Intern",
            "company": "Marriott International",
            "location": "Kuala Lumpur",
            "description": "Support the front desk.",
            "employment_type": "",
        },
        KL,
    )
    assert kept is not None
    assert kept["category"] == "hotel"
    assert screen_city(_job(location="Kuala Lumpur", company="Marriott International", title="Front Office Intern"), CITY) is None
