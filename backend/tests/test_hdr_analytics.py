from app.services.hdr_analytics import hdr_bucket


def test_hdr_buckets_are_exclusive():
    assert hdr_bucket('Dolby Vision Profile 8.1, HDR10') == 'Dolby Vision P8.1'
    assert hdr_bucket('Dolby Vision Profile 7 FEL') == 'Dolby Vision P7'
    assert hdr_bucket('DOVI 7MEL') == 'Dolby Vision P7 MEL'
    assert hdr_bucket('Dolby Vision') == 'Dolby Vision · профиль не указан'
    assert hdr_bucket('HDR10+') == 'HDR10+'
    assert hdr_bucket('HDR10PLUS') == 'HDR10+'
    assert hdr_bucket('HDR10') == 'HDR10'
    assert hdr_bucket('HLG') == 'HLG'
    assert hdr_bucket(None) == 'SDR / неизвестно'
