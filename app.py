
import streamlit as st
import pandas as pd
import requests
import sqlite3
import plotly.express as px

from datetime import date, timedelta, datetime
from streamlit_autorefresh import st_autorefresh

# -----------------------------------
# 1. PAGE CONFIGURATION
# -----------------------------------

st.set_page_config(
    page_title="Monthly Weather Dashboard",
    page_icon="🌦️",
    layout="wide"
)

st.title("🌦️ Monthly Weather Monitoring Dashboard")
st.caption("Worldwide weather monitoring | Python Project")

DB_NAME = "weather.db"

# -----------------------------------
# 2. DATABASE CONNECTION
# -----------------------------------

def create_database():

    connection = sqlite3.connect(DB_NAME)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS weather_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT,
            country TEXT,
            weather_date TEXT,
            data_type TEXT,
            max_temp REAL,
            min_temp REAL,
            humidity REAL,
            rainfall REAL,
            wind_speed REAL,
            weather_code INTEGER,
            updated_at TEXT,
            UNIQUE(city, country, weather_date, data_type)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS current_weather (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT,
            country TEXT,
            temperature REAL,
            humidity REAL,
            wind_speed REAL,
            weather_code INTEGER,
            updated_at TEXT
        )
    """)

    connection.commit()
    connection.close()


create_database()


# -----------------------------------
# 3. WORLDWIDE CITY SEARCH
# -----------------------------------

def search_city(city_name):

    url = "https://geocoding-api.open-meteo.com/v1/search"

    params = {
        "name": city_name,
        "count": 10,
        "language": "en",
        "format": "json"
    }

    response = requests.get(
        url,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    return response.json().get("results", [])


# -----------------------------------
# 4. HISTORICAL WEATHER API
# -----------------------------------

def get_historical_weather(latitude, longitude):

    today = date.today()

    end_date = today - timedelta(days=1)
    start_date = end_date - timedelta(days=29)

    url = "https://archive-api.open-meteo.com/v1/archive"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "temperature_2m_mean",
            "relative_humidity_2m_mean",
            "precipitation_sum",
            "wind_speed_10m_max",
            "weather_code"
        ],
        "timezone": "auto"
    }

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response.json()


# -----------------------------------
# 5. CURRENT WEATHER + FORECAST API
# -----------------------------------

def get_current_and_forecast(latitude, longitude):

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": latitude,
        "longitude": longitude,

        "current": [
            "temperature_2m",
            "relative_humidity_2m",
            "apparent_temperature",
            "precipitation",
            "weather_code",
            "wind_speed_10m",
            "wind_direction_10m"
        ],

        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "relative_humidity_2m_mean",
            "precipitation_sum",
            "wind_speed_10m_max",
            "weather_code"
        ],

        "forecast_days": 16,
        "timezone": "auto"
    }

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response.json()


# -----------------------------------
# 6. WEATHER CONDITION DESCRIPTION
# -----------------------------------

def weather_description(code):

    conditions = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snowfall",
        73: "Moderate snowfall",
        75: "Heavy snowfall",
        80: "Rain showers",
        81: "Moderate showers",
        82: "Violent showers",
        95: "Thunderstorm"
    }

    return conditions.get(code, "Other weather condition")


# -----------------------------------
# 7. SAVE DAILY WEATHER TO DATABASE
# -----------------------------------

def save_weather(dataframe, city, country, data_type):

    connection = sqlite3.connect(DB_NAME)

    for _, row in dataframe.iterrows():

        connection.execute("""
            INSERT INTO weather_records (
                city, country, weather_date, data_type,
                max_temp, min_temp, humidity,
                rainfall, wind_speed, weather_code, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(city, country, weather_date, data_type)
            DO UPDATE SET
                max_temp=excluded.max_temp,
                min_temp=excluded.min_temp,
                humidity=excluded.humidity,
                rainfall=excluded.rainfall,
                wind_speed=excluded.wind_speed,
                weather_code=excluded.weather_code,
                updated_at=excluded.updated_at
        """, (
            city,
            country,
            str(row["date"]),
            data_type,
            row["max_temp"],
            row["min_temp"],
            row["humidity"],
            row["rainfall"],
            row["wind_speed"],
            row["weather_code"],
            datetime.now().isoformat()
        ))

    connection.commit()
    connection.close()


# -----------------------------------
# 8. CONVERT API DATA INTO DATAFRAME
# -----------------------------------

def convert_weather_data(api_data):

    daily = api_data["daily"]

    dataframe = pd.DataFrame({
        "date": daily["time"],
        "max_temp": daily["temperature_2m_max"],
        "min_temp": daily["temperature_2m_min"],
        "humidity": daily.get(
            "relative_humidity_2m_mean"
        ),
        "rainfall": daily["precipitation_sum"],
        "wind_speed": daily["wind_speed_10m_max"],
        "weather_code": daily["weather_code"]
    })

    return dataframe


# -----------------------------------
# 9. SAVE CURRENT WEATHER
# -----------------------------------

def save_current_weather(current, city, country):

    connection = sqlite3.connect(DB_NAME)

    connection.execute("""
        INSERT INTO current_weather (
            city, country, temperature,
            humidity, wind_speed,
            weather_code, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        city,
        country,
        current["temperature_2m"],
        current["relative_humidity_2m"],
        current["wind_speed_10m"],
        current["weather_code"],
        datetime.now().isoformat()
    ))

    connection.commit()
    connection.close()


# -----------------------------------
# 10. SIDEBAR
# -----------------------------------

st.sidebar.header("🌍 Location Settings")

city_input = st.sidebar.text_input(
    "Search worldwide city",
    value="Bengaluru"
)

if st.sidebar.button("Search City"):

    if city_input.strip():

        try:
            results = search_city(city_input.strip())

            if results:

                st.session_state["city_results"] = results

            else:
                st.sidebar.warning("City not found.")

        except requests.RequestException as error:
            st.sidebar.error(f"Search failed: {error}")

    else:
        st.sidebar.warning("Enter a city name.")

results = st.session_state.get("city_results")

if not results:

    try:
        results = search_city("Bengaluru")
    except requests.RequestException:
        results = []

if not results:

    st.error("Unable to connect to the weather service.")
    st.stop()

city_options = [
    f"{item['name']}, {item.get('admin1', '')}, "
    f"{item.get('country', '')}"
    for item in results
]

selected_city = st.sidebar.selectbox(
    "Select city",
    options=range(len(results)),
    format_func=lambda x: city_options[x]
)

location = results[selected_city]

city = location["name"]
country = location.get("country", "Unknown")
latitude = location["latitude"]
longitude = location["longitude"]

st.sidebar.write(f"Latitude: {latitude}")
st.sidebar.write(f"Longitude: {longitude}")


# -----------------------------------
# 11. AUTO REFRESH EVERY 30 MINUTES
# -----------------------------------

st_autorefresh(
    interval=30 * 60 * 1000,
    key="weather_refresh"
)


# -----------------------------------
# 12. FETCH WEATHER DATA
# -----------------------------------

st.subheader(f"📍 {city}, {country}")

try:

    with st.spinner("Loading weather information..."):

        historical_api = get_historical_weather(
            latitude,
            longitude
        )

        forecast_api = get_current_and_forecast(
            latitude,
            longitude
        )

    historical_df = convert_weather_data(historical_api)

    forecast_df = convert_weather_data(forecast_api)

    current = forecast_api["current"]

    save_weather(
        historical_df,
        city,
        country,
        "Historical"
    )

    save_weather(
        forecast_df,
        city,
        country,
        "Forecast"
    )

    save_current_weather(current, city, country)

except (requests.RequestException, KeyError, ValueError) as error:

    st.error(f"Unable to retrieve weather data: {error}")
    st.stop()


# -----------------------------------
# 13. CURRENT WEATHER CARDS
# -----------------------------------

st.subheader("🌤️ Current Weather")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Temperature",
    f"{current['temperature_2m']} °C"
)

col2.metric(
    "Humidity",
    f"{current['relative_humidity_2m']} %"
)

col3.metric(
    "Wind Speed",
    f"{current['wind_speed_10m']} km/h"
)

col4.metric(
    "Feels Like",
    f"{current['apparent_temperature']} °C"
)

st.info(
    weather_description(current["weather_code"])
)

st.caption(
    f"Current weather observation time: "
    f"{current['time']} ({forecast_api.get('timezone', 'local time')})"
)


# -----------------------------------
# 14. HISTORICAL WEATHER ANALYSIS
# -----------------------------------

st.divider()

st.subheader("📊 Previous 30 Days – Historical Weather")

avg_temp = historical_df["max_temp"].mean()
avg_humidity = historical_df["humidity"].mean()
total_rain = historical_df["rainfall"].sum()
avg_wind = historical_df["wind_speed"].mean()

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Average Maximum Temperature",
    f"{avg_temp:.1f} °C"
)

col2.metric(
    "Average Humidity",
    f"{avg_humidity:.1f} %"
)

col3.metric(
    "Total Rainfall",
    f"{total_rain:.1f} mm"
)

col4.metric(
    "Average Maximum Wind",
    f"{avg_wind:.1f} km/h"
)


# -----------------------------------
# 15. TEMPERATURE CHART
# -----------------------------------

st.subheader("🌡️ Historical Temperature Trend")

fig = px.line(
    historical_df,
    x="date",
    y=["max_temp", "min_temp"],
    markers=True,
    title="Daily Maximum and Minimum Temperature"
)

fig.update_layout(
    xaxis_title="Date",
    yaxis_title="Temperature (°C)",
    legend_title="Temperature"
)

st.plotly_chart(fig, use_container_width=True)


# -----------------------------------
# 16. RAINFALL CHART
# -----------------------------------

st.subheader("🌧️ Daily Rainfall Analysis")

rain_chart = px.bar(
    historical_df,
    x="date",
    y="rainfall",
    title="Daily Rainfall (mm)"
)

st.plotly_chart(
    rain_chart,
    use_container_width=True
)


# -----------------------------------
# 17. HUMIDITY CHART
# -----------------------------------

st.subheader("💧 Humidity Analysis")

humidity_chart = px.line(
    historical_df,
    x="date",
    y="humidity",
    markers=True,
    title="Daily Average Humidity"
)

st.plotly_chart(
    humidity_chart,
    use_container_width=True
)


# -----------------------------------
# 18. HISTORICAL WEATHER TABLE
# -----------------------------------

st.subheader("📅 Historical Daily Records")

display_history = historical_df.copy()

display_history["condition"] = (
    display_history["weather_code"].apply(weather_description)
)

st.dataframe(
    display_history,
    use_container_width=True,
    hide_index=True
)


# -----------------------------------
# 19. FUTURE WEATHER FORECAST
# -----------------------------------

st.divider()

st.subheader("🔮 Upcoming Weather Forecast")

forecast_df["condition"] = (
    forecast_df["weather_code"].apply(weather_description)
)

st.dataframe(
    forecast_df,
    use_container_width=True,
    hide_index=True
)


# -----------------------------------
# 20. FORECAST TEMPERATURE CHART
# -----------------------------------

forecast_chart = px.line(
    forecast_df,
    x="date",
    y=["max_temp", "min_temp"],
    markers=True,
    title="Upcoming Temperature Forecast"
)

st.plotly_chart(
    forecast_chart,
    use_container_width=True
)


# -----------------------------------
# 21. DOWNLOAD REPORT
# -----------------------------------

st.subheader("📥 Download Weather Report")

csv_data = historical_df.to_csv(index=False)

st.download_button(
    label="Download Historical Weather CSV",
    data=csv_data,
    file_name=f"{city}_historical_weather.csv",
    mime="text/csv"
)


# -----------------------------------
# 22. FOOTER
# -----------------------------------

st.divider()

st.caption(
    "Monthly Weather Dashboard | "
    "Built using Python, Streamlit, Pandas, Plotly and SQLite. "
    "Weather data provided by Open-Meteo."
)

st.caption(
    f"Last dashboard update: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)
