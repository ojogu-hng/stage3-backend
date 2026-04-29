import httpx
from typing import Optional


class ExternalAPIError(Exception):
    def __init__(self, api_name: str, message: str = "returned an invalid response"):
        self.api_name = api_name
        self.message = f"{api_name} {message}"
        super().__init__(self.message)


class ExternalAPIClient:
    def __init__(self):
        self.genderize_url = "https://api.genderize.io"
        self.agify_url = "https://api.agify.io"
        self.nationalize_url = "https://api.nationalize.io"
    
    async def fetch_genderize(self, name: str) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{self.genderize_url}/", params={"name": name})
            response.raise_for_status()
            data = response.json()
            
            if data.get("gender") is None or data.get("count", 0) == 0:
                raise ExternalAPIError("Genderize")
            
            return {
                "gender": data.get("gender"),
                "probability": data.get("probability"),
                "count": data.get("count")
            }
    
    async def fetch_agify(self, name: str) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{self.agify_url}/", params={"name": name})
            response.raise_for_status()
            data = response.json()
            
            if data.get("age") is None:
                raise ExternalAPIError("Agify")
            
            return {"age": data.get("age")}
    
    async def fetch_nationalize(self, name: str) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{self.nationalize_url}/", params={"name": name})
            response.raise_for_status()
            data = response.json()
            
            countries = data.get("country", [])
            if not countries:
                raise ExternalAPIError("Nationalize")
            
            top_country = max(countries, key=lambda x: x.get("probability", 0))
            
            return {
                "country_id": top_country.get("country_id"),
                "probability": top_country.get("probability")
            }
    
    async def fetch_all(self, name: str) -> dict:
        gender_data = await self.fetch_genderize(name)
        age_data = await self.fetch_agify(name)
        country_data = await self.fetch_nationalize(name)
        
        return {
            "gender": gender_data["gender"],
            "gender_probability": gender_data["probability"],
            "sample_size": gender_data["count"],
            "age": age_data["age"],
            "country_id": country_data["country_id"],
            "country_probability": country_data["probability"]
        }


def classify_age_group(age: int) -> str:
    if age <= 12:
        return "child"
    elif age <= 19:
        return "teenager"
    elif age <= 59:
        return "adult"
    else:
        return "senior"


external_api_client = ExternalAPIClient()