from flask import Flask, render_template, request, jsonify
import speech_recognition as sr
import pyttsx3
import requests
import json
import os
from threading import Lock

from dotenv import load_dotenv

app = Flask(__name__)
load_dotenv()

# Global variables
tts_lock = Lock()
recognizer = sr.Recognizer()

class WeatherAgent:
    def __init__(self, api_key):
        self.api_key = api_key
    
    def get_weather(self, city, country=None):
        """Fetch weather data from OpenWeatherMap API"""
        try:
            if country:
                location = f"{city},{country}"
            else:
                location = city
            
            base_url = "http://api.openweathermap.org/data/2.5/weather"
            params = {
                'q': location,
                'appid': self.api_key,
                'units': 'metric'
            }
            
            response = requests.get(base_url, params=params, timeout=10)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                return {"error": "City not found"}
            else:
                return {"error": "Unable to fetch weather data"}
                
        except requests.exceptions.RequestException as e:
            return {"error": f"Connection error: {str(e)}"}
    
    def process_weather_data(self, data):
        """Process weather data and create a response"""
        if "error" in data:
            return data["error"]
        
        try:
            city = data['name']
            country = data['sys']['country']
            temp = round(data['main']['temp'])
            feels_like = round(data['main']['feels_like'])
            humidity = data['main']['humidity']
            description = data['weather'][0]['description']
            wind_speed = round(data['wind']['speed'] * 3.6)
            
            response = f"The weather in {city}, {country} is currently {description}. "
            response += f"The temperature is {temp}°C, but it feels like {feels_like}°C. "
            response += f"Humidity is at {humidity}%, and wind speed is {wind_speed} km/h."
            
            return response
            
        except KeyError as e:
            return "Sorry, I couldn't process the weather data properly."
    
    def extract_location(self, text):
        """Extract city and country from user's text"""
        text = text.lower().strip()
        
        # Remove punctuation from the end of the text (fixes "London?" issue)
        import string
        text = text.strip(string.punctuation)
        
        phrases_to_remove = [
            "what's the weather in",
            "what is the weather in",
            "weather in",
            "weather for",
            "how's the weather in",
            "how is the weather in",
            "tell me the weather in",
            "tell me the weather for",
            "hey sunny"
        ]
        
        for phrase in phrases_to_remove:
            text = text.replace(phrase, "").strip()
        
        # Clean punctuation again after removing phrases
        text = text.strip(string.punctuation)
        
        country = None
        city = text
        
        if " in " in text:
            parts = text.split(" in ")
            if len(parts) == 2:
                city = parts[0].strip()
                country = parts[1].strip()
        elif "," in text:
            parts = text.split(",")
            if len(parts) == 2:
                city = parts[0].strip()
                country = parts[1].strip()
        
        return city, country

# Initialize weather agent
API_KEY = os.getenv("OPENWEATHER_API_KEY")
if not API_KEY:
    print("WARNING: OPENWEATHER_API_KEY not found in environment variables!")

weather_agent = WeatherAgent(API_KEY)

def speak_text(text):
    """Text-to-speech function"""
    with tts_lock:
        try:
            engine = pyttsx3.init('sapi5')
            engine.setProperty('rate', 150)
            engine.setProperty('volume', 1.0)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
            del engine
            return True
        except Exception as e:
            print(f"TTS Error: {e}")
            return False

def listen_microphone():
    """Listen to microphone and return text"""
    try:
        with sr.Microphone(device_index=5) as source:
            print("Listening...")
            recognizer.adjust_for_ambient_noise(source, duration=1)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
            text = recognizer.recognize_google(audio)
            print(f"Heard: {text}")
            return {"success": True, "text": text}
    except sr.WaitTimeoutError:
        return {"success": False, "error": "Timeout - no speech detected"}
    except sr.UnknownValueError:
        return {"success": False, "error": "Could not understand audio"}
    except sr.RequestError as e:
        return {"success": False, "error": f"Speech recognition error: {e}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.route('/')
def index():
    """Render the main page"""
    return render_template('index.html')

@app.route('/listen', methods=['POST'])
def listen():
    """Listen to microphone and return transcribed text"""
    result = listen_microphone()
    return jsonify(result)

@app.route('/speak', methods=['POST'])
def speak():
    """Speak the provided text"""
    data = request.json
    text = data.get('text', '')
    
    if text:
        success = speak_text(text)
        return jsonify({"success": success})
    return jsonify({"success": False, "error": "No text provided"})

@app.route('/weather', methods=['POST'])
def get_weather():
    """Get weather information for a city"""
    data = request.json
    query = data.get('query', '')
    
    if not query:
        return jsonify({"success": False, "error": "No query provided"})
    
    # Extract city and country from query
    city, country = weather_agent.extract_location(query)
    
    if not city:
        return jsonify({"success": False, "error": "Could not identify city from query"})
    
    # Get weather data
    weather_data = weather_agent.get_weather(city, country)
    response_text = weather_agent.process_weather_data(weather_data)
    
    return jsonify({
        "success": True,
        "city": city,
        "country": country,
        "response": response_text
    })

@app.route('/process', methods=['POST'])
def process():
    """Complete process: listen -> get weather -> speak"""
    data = request.json
    mode = data.get('mode', 'text')  # 'text' or 'voice'
    
    if mode == 'voice':
        # Listen to microphone
        listen_result = listen_microphone()
        if not listen_result.get('success'):
            return jsonify(listen_result)
        
        query = listen_result['text']
    else:
        query = data.get('query', '')
    
    if not query:
        return jsonify({"success": False, "error": "No query provided"})
    
    # Extract location
    city, country = weather_agent.extract_location(query)
    
    if not city:
        error_msg = "I didn't catch the city name. Please try again."
        if mode == 'voice':
            speak_text(error_msg)
        return jsonify({"success": False, "error": error_msg, "query": query})
    
    # Get weather
    weather_data = weather_agent.get_weather(city, country)
    response_text = weather_agent.process_weather_data(weather_data)
    
    # Speak response if in voice mode
    if mode == 'voice':
        speak_text(response_text)
    
    return jsonify({
        "success": True,
        "query": query,
        "city": city,
        "country": country,
        "response": response_text
    })

if __name__ == '__main__':
    print("=" * 50)
    print("Flask Weather Agent Server")
    print("=" * 50) 
    print("Server starting on http://localhost:5000")
    print("Open this URL in your browser to access the web app")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)