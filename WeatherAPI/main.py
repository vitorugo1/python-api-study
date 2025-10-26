from contextlib import asynccontextmanager
import os
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPEN_WEATHER_KEY")

db ={}

# Context Manager: Valida a API Key na inicialização do app
@asynccontextmanager
async def lifespan(app: FastAPI):
    if not api_key:
        print("ERROR: OPEN_WEATHER_KEY not found")
        # Para o app falhar na inicialização
        raise ValueError("OPEN_WEATHER_KEY não encontrada")
    yield
    # Limpeza
    db.clear()


app = FastAPI()


class LocationLatLon(BaseModel):
    model_config = {"extra": "forbid"}
    lat: float
    lon: float

class WeatherResponse(BaseModel):
    main: dict
    weather: list
    name: str

# Endpoint que recebe os valores de longitude e latitude para armazenamento no DB sem retornar conteudo status:204
@app.post("/location/", status_code=204)
async def create_location(location: LocationLatLon):
    db['last_loc'] = location.model_dump()
    return


@app.get("/weather", response_model=WeatherResponse)
async def get_weather():
    # Checagem da API Key, apesar da checagem anterior do lifespan
    if not api_key:
        raise HTTPException(status_code=500, detail="OPEN_WEATHER_KEY not found")
    # Busca no DB
    loc_data = db.get('last_loc')
    if not loc_data:
        raise HTTPException(status_code=404, detail="Location is undefined. Define a POST in /location/ first")
    
    # Prepara os params
    params = {
        'lat': loc_data['lat'], 
        'lon':loc_data['lon'], 
        'appid':api_key,
        'units': 'metric' #Celsius
    }

    # API call 
    try:
        async with httpx.AsyncClient() as client:
            api_call = await client.get('https://api.openweathermap.org/data/2.5/weather', params=params)
        
        # Verificação da API externa
        api_call.raise_for_status() # Levanta um erro HTTP se for 4xx ou 5xx

        return api_call.json()

    except httpx.HTTPStatusError as e:
        # Erro da API externa (ex: 401 Unauthorized - Chave errada)
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"API Error for time: {e.response.json().get('message', 'Unknown error')}"
        )
    except httpx.RequestError as e:
        # Erro de rede (não conseguiu conectar)
        raise HTTPException(
            status_code=503,
            detail=f"Unable to connect: {str(e)}"
        )