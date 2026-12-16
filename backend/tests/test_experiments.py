import httpx
from fastapi import FastAPI

from app.experiments import assign_variant
from app.textprep import Variant

BRIAN = "nPczCjzI2devNBz1zQrb"
KEY = {"X-ElevenLabs-Key": "sk_" + "0" * 48}
INSTALLS = [f"install-{n}" for n in range(1_000)]


def install_for(variant: Variant) -> str:
    """The first install the assignment puts in [variant]."""
    return next((i for i in INSTALLS if assign_variant(i) is variant), "no-install-gets-it")


# Plain prose: both variants speak it the same way, so only prep_version tells them apart.
PLAIN = "Readout reads articles aloud while you walk, cook or commute."


def test_an_install_always_gets_the_same_variant() -> None:
    assert [assign_variant(i) for i in INSTALLS] == [assign_variant(i) for i in INSTALLS]


def test_installs_split_about_evenly() -> None:
    share = sum(assign_variant(i) is Variant.API for i in INSTALLS) / len(INSTALLS)

    assert 0.45 <= share <= 0.55


async def test_config_tells_an_install_its_variant(client: httpx.AsyncClient) -> None:
    for install, variant in [
        (install_for(Variant.RULES), "rules"),
        (install_for(Variant.API), "api"),
    ]:
        response = await client.get("/v1/config", params={"install_id": install})

        assert response.status_code == 200
        assert response.json() == {"text_prep_variant": variant}


async def test_config_needs_an_install_id(client: httpx.AsyncClient) -> None:
    assert (await client.get("/v1/config")).status_code == 422


async def post(client: httpx.AsyncClient, text: str, install: str | None) -> dict:
    body = {"text": text, "voice_id": BRIAN, "install_id": install}
    response = await client.post("/v1/documents", json=body, headers=KEY)
    assert response.status_code == 200
    return response.json()


async def test_documents_follow_the_installs_variant(
    client: httpx.AsyncClient, api: FastAPI
) -> None:
    rules = await post(client, "Version 2.1 shipped in 2024.", install_for(Variant.RULES))
    api_variant = await post(client, "Version 2.1 shipped in 2024.", install_for(Variant.API))

    assert (rules["variant"], rules["prep_version"]) == ("rules", "rules-1")
    assert (api_variant["variant"], api_variant["prep_version"]) == ("api", "api-1")
    # The api variant leaves numbers to ElevenLabs, and asks it to normalise them.
    assert (
        rules["chunks"][0]["spoken_text"] == "Version two point one shipped in twenty twenty-four."
    )
    assert api_variant["chunks"][0]["spoken_text"] == "Version 2.1 shipped in 2024."
    store = api.state.store
    assert (await store.get_spec(rules["chunks"][0]["hash"])).upstream_normalization is False
    assert (await store.get_spec(api_variant["chunks"][0]["hash"])).upstream_normalization is True


async def test_without_an_install_id_documents_use_the_rules(client: httpx.AsyncClient) -> None:
    assert (await post(client, PLAIN, None))["variant"] == "rules"


async def test_the_same_text_is_cached_separately_per_variant(client: httpx.AsyncClient) -> None:
    rules = (await post(client, PLAIN, install_for(Variant.RULES)))["chunks"][0]
    api_variant = (await post(client, PLAIN, install_for(Variant.API)))["chunks"][0]

    assert rules["spoken_text"] == api_variant["spoken_text"]
    assert rules["hash"] != api_variant["hash"]
