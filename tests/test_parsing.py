from app.services.parsing_service import extract

DISTS = [(1, "عميد")]


def test_new_registration_message():
    r = extract(
        "كمان اشتراك ل عبد اللطيف محمود العمول، اشتراك شامل ٦ شهور بقيمة 50 شيكل، بتسجلو على عميد.",
        DISTS,
    )
    assert r.subscriber_name == "عبد اللطيف محمود العمول"
    assert r.duration_months == 6
    assert r.distributor_id == 1
    assert r.documentation_type == "new_registration"
    assert r.missing == []


def test_activation_message_extracts_requester_and_distributor_separately():
    r = extract(
        "للتوثيق، تم تفعيل اشتراك سبيس تڤ ٦ شهور شامل ل بهاء اسماعيل ابو حمدان قيسيه، "
        "بناء على طلب عميد مخارزة، تسجل 50 شيكل على عميد.",
        DISTS,
    )
    assert r.subscriber_name == "بهاء اسماعيل ابو حمدان قيسيه"
    assert r.duration_months == 6
    assert r.requesting_person == "عميد مخارزة"
    assert r.distributor_id == 1
    assert r.documentation_type == "activation"
    assert r.requesting_person != r.distributor_name


def test_annual_expression_and_hamza_preserved():
    r = extract("اشتراك سنة لمحمد أحمد على عميد، بناءً على طلب عميد مخارزة.", DISTS)
    assert r.duration_months == 12
    assert r.subscriber_name == "محمد أحمد"
    assert r.requesting_person == "عميد مخارزة"


def test_western_and_arabic_digits():
    r1 = extract("اشتراك 12 شهر لخالد يوسف على عميد", DISTS)
    r2 = extract("اشتراك ٦ شهور لخالد يوسف على عميد", DISTS)
    assert r1.duration_months == 12
    assert r2.duration_months == 6


def test_missing_fields_are_reported_not_guessed():
    r = extract("اشتراك لشخص ما", DISTS)
    assert "الحساب المسجل عليه" in r.missing
    assert "مدة الاشتراك" in r.missing


def test_ambiguous_distributor_requires_confirmation():
    dists = [(1, "سالم محمد"), (2, "سالم أحمد")]
    r = extract("اشتراك سنة لشخص على سالم", dists)
    assert r.distributor_id is None
    assert r.distributor_candidate == "سالم"
    assert r.warnings


def test_price_infers_duration_when_missing():
    r = extract("اشتراك لسامر خليل على عميد بقيمة 90 شيكل", DISTS)
    assert r.duration_months == 12
