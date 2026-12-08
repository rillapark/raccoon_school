from app.privacy import mask, mask_profile


def test_masks_email_and_phone():
    text = "연락처 rilla.park+job@example.co.kr / 010-1234-5678 / 01098765432 / +82 10 1111 2222 / 02-123-4567"
    out = mask(text)
    assert "@" not in out
    assert out.count("[전화번호]") == 4
    assert "[이메일]" in out


def test_masks_names():
    assert mask("릴라씨는 릴라입니다", ["릴라"]) == "[이름]씨는 [이름]입니다"


def test_keeps_ordinary_numbers():
    assert mask("경력 3년, 2024년 프로젝트, 연봉 5000만원") == "경력 3년, 2024년 프로젝트, 연봉 5000만원"


def test_mask_profile_deep():
    profile = {
        "name": "릴라",
        "current_role": "분석가 (rilla@example.com)",
        "projects": ["릴라의 대시보드", {"desc": "문의 010-1234-5678"}],
        "years_of_experience": 3,
    }
    out = mask_profile(profile)
    assert out["name"] == "[이름]"
    assert out["current_role"] == "분석가 ([이메일])"
    assert out["projects"] == ["[이름]의 대시보드", {"desc": "문의 [전화번호]"}]
    assert out["years_of_experience"] == 3
    assert profile["name"] == "릴라"  # original untouched
