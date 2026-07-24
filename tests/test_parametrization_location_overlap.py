from simplm_parametrization.transform import parametrization


def test_overlapping_location_entries_apply_parameter_once(monkeypatch):
    mapping = {
        "parameters": {
            "energy efficiency M/C": {
                "flows": [
                    {
                        "material": "all",
                        "stage": "all",
                        "names_included": "diesel",
                    }
                ]
            }
        }
    }

    parameter_values = {
        "energy efficiency M/C": [
            {"value": 0.2, "default": 0, "location": ["CH", "DE"]},
            {"value": 0.1, "default": 0, "location": ["CH"]},
        ]
    }

    activities = [
        {
            "name": "[M] Demo activity",
            "location": "CH",
            "exchanges": [
                {
                    "name": "diesel, burned",
                    "type": "technosphere",
                    "amount": 100.0,
                    "unit": "liter",
                }
            ],
        }
    ]

    monkeypatch.setattr(parametrization, "load_yaml", lambda _: mapping)
    monkeypatch.setattr(parametrization, "_load_stage_aliases", lambda: {"mining": ["[M]"]})
    monkeypatch.setattr(parametrization, "_load_material_aliases", lambda: {})

    result = parametrization.apply_parameters(activities, parameter_values, bg_db="bg")

    exchange = result[0]["exchanges"][0]
    assert exchange["amount"] == 80.0

    comment = str(exchange.get("comment", ""))
    assert comment.count('Applying the parameter "energy efficiency M/C"') == 1
