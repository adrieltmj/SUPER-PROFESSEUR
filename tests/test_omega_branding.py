from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_square_branding(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"brand.sqlite")))) as client:
        page=client.get("/atelier")
        assert '/atelier/brand/dark.webp' in page.text
        assert '/atelier/brand/light.webp' in page.text
        assert "img-src 'self'" in page.headers["Content-Security-Policy"]
        variants=[]
        for name in ("light","dark"):
            response=client.get(f"/atelier/brand/{name}.webp")
            assert response.status_code==200
            assert response.headers["Content-Type"]=="image/webp"
            with Image.open(BytesIO(response.content)) as image:
                assert image.size==(144,144)
                image.load()
            variants.append(response.content)
        assert variants[0]!=variants[1]
        assert client.get("/atelier/brand/unknown.webp").status_code==404
