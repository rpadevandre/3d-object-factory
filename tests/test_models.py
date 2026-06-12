from factory.models import Asset, Opportunity, ProductSpec, Task


def test_ids_have_prefixes():
    assert Opportunity(niche="x").id.startswith("opp-")
    assert Asset(spec_id="spc-1").id.startswith("ast-")
    assert Task(type="t").id.startswith("t-")


def test_spec_defaults():
    spec = ProductSpec(opportunity_id="o", persona_id="p", name="Pack")
    assert "glb" in spec.formats and spec.status == "approved"
