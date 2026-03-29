#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import requests
import folium
from folium.plugins import HeatMap
import pandas as pd
from datetime import datetime
import time

class RocketWeatherAnalyzer:
    """
    Uzay roketi fırlatmak için optimal hava durumu koşullarını analiz eden sınıf
    """
    
    def __init__(self, cities_file="world_cities.json"):
        self.cities_file = cities_file
        self.weather_data = []
        self.scores = []
        
    def load_cities(self):
        """Şehirleri JSON dosyasından yükle"""
        with open(self.cities_file, 'r', encoding='utf-8') as f:
            self.cities = json.load(f)
        print(f"✓ {len(self.cities)} şehir yüklendi")
        return self.cities
    
    def fetch_weather(self):
        """Open-Meteo API'den hava durumu verisi çek (rate limiting ile)"""
        print("\n📡 Open-Meteo API'den hava durumu verisi çekiliyor...\n")
        
        success_count = 0
        for idx, city in enumerate(self.cities, 1):
            try:
                # Open-Meteo API endpoint
                url = "https://api.open-meteo.com/v1/forecast"
                params = {
                    "latitude": city["lat"],
                    "longitude": city["lon"],
                    "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m,cloud_cover",
                    "timezone": "auto"
                }
                
                response = requests.get(url, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                
                current = data["current"]
                city_weather = {
                    "name": city["name"],
                    "country": city["country"],
                    "lat": city["lat"],
                    "lon": city["lon"],
                    "temperature": current["temperature_2m"],
                    "humidity": current["relative_humidity_2m"],
                    "weather_code": current["weather_code"],
                    "wind_speed": current["wind_speed_10m"],
                    "cloud_cover": current["cloud_cover"],
                    "timestamp": current.get("time", datetime.now().isoformat())
                }
                
                self.weather_data.append(city_weather)
                success_count += 1
                
                print(f"  [{idx:2d}/{len(self.cities)}] ✓ {city['name']:<20} ({city['country']:<12})")
                
                # Rate limiting - her 2 şehirden sonra 0.2 saniye bekle
                if idx % 2 == 0:
                    time.sleep(0.2)
                    
            except requests.exceptions.Timeout:
                print(f"  [{idx:2d}/{len(self.cities)}] ⏱️  {city['name']:<20} - Timeout")
                continue
            except requests.exceptions.ConnectionError:
                print(f"  [{idx:2d}/{len(self.cities)}] ✗ {city['name']:<20} - Bağlantı hatası")
                continue
            except Exception as e:
                print(f"  [{idx:2d}/{len(self.cities)}] ✗ {city['name']:<20} - {str(e)[:30]}")
                continue
        
        print(f"\n✅ {success_count}/{len(self.cities)} şehirden başarılı veri alındı\n")
        return self.weather_data
    
    def wmo_code_to_description(self, code):
        """WMO hava kodu tanımlamasını yap"""
        weather_codes = {
            0: "Açık", 1: "Çoğunlukla Açık", 2: "Kısmen Bulutlu", 3: "Bulutlu",
            45: "Sisli", 48: "Sisli", 51: "Hafif Yağmur", 53: "Orta Yağmur", 
            55: "Ağır Yağmur", 61: "Hafif Yağmur", 63: "Orta Yağmur", 
            65: "Ağır Yağmur", 71: "Hafif Kar", 73: "Kar", 75: "Ağır Kar",
            77: "Kar Taneciği", 80: "Hafif Sağanak", 81: "Orta Sağanak", 
            82: "Ağır Sağanak", 85: "Hafif Kar Sağanağı", 86: "Ağır Kar Sağanağı",
            95: "Fırtınalı", 96: "Fırtınalı Dolu", 99: "Fırtınalı Kar"
        }
        return weather_codes.get(code, f"Kod: {code}")
    
    def calculate_rocket_score(self, weather_point):
        """
        Roket fırlatması için hava durumu puanı hesapla
        
        Puanlama Sistemi:
        - Hava durumu (0-90 puan)
        - Nem (0-10 puan)
        - Bonus/Malus kombinasyonları
        
        Total: 0-100 puan
        """
        
        # 1. HAVA DURUMU PUANI (0-90)
        code = weather_point["weather_code"]
        
        if code == 0:  # Açık
            weather_score = 90
        elif code == 1:  # Çoğunlukla açık
            weather_score = 85
        elif code == 2:  # Kısmen bulutlu
            weather_score = 75
        elif code == 3:  # Bulutlu
            weather_score = 60
        elif code in [45, 48]:  # Sisli
            weather_score = 40
        elif code in [51, 53]:  # Hafif-Orta yağmur
            weather_score = 30
        elif code in [55, 61, 63, 65]:  # Ağır yağmur
            weather_score = 15
        elif code in [71, 73, 75, 77]:  # Kar
            weather_score = 10
        elif code in [80, 81, 82]:  # Sağanak
            weather_score = 20
        elif code in [85, 86]:  # Kar sağanağı
            weather_score = 5
        elif code in [95, 96, 99]:  # Fırtınalı
            weather_score = 0
        else:
            weather_score = 50
        
        # 2. NEM PUANI (0-10)
        humidity = weather_point["humidity"]
        
        if humidity < 20:  # Çok düşük nem (optimal)
            humidity_score = 10
        elif humidity < 40:  # Düşük nem (iyi)
            humidity_score = 9
        elif humidity < 60:  # Orta nem
            humidity_score = 7
        elif humidity < 80:  # Yüksek nem
            humidity_score = 3
        else:  # Çok yüksek nem
            humidity_score = 0
        
        # 3. KOMBINASYON BONUSLARI/MALUS
        bonus = 0
        
        # A) Az nem + Güneşli = En İdeal (bonus)
        if humidity < 30 and code == 0:
            bonus += 8  # +8 bonus
        
        # B) Az nem + Kısmen Bulutlu = İyi (az bonus)
        elif humidity < 30 and code == 2:
            bonus += 3
        
        # C) Rüzgar penalitesi (roket fırlatmada olumsuz)
        wind_speed = weather_point["wind_speed"]
        if wind_speed > 40:  # Çok güçlü rüzgar
            bonus -= 5
        elif wind_speed > 30:  # Güçlü rüzgar
            bonus -= 3
        elif wind_speed > 20:  # Orta rüzgar
            bonus -= 1
        
        # D) Bulut örtüsü (yer operasyonları için)
        cloud_cover = weather_point["cloud_cover"]
        if cloud_cover > 90 and code == 3:
            bonus -= 2
        
        # Final score hesaplaması
        total_score = weather_score + humidity_score + bonus
        
        # Minimum 0, maksimum 100
        total_score = max(0, min(100, total_score))
        
        return {
            "name": weather_point["name"],
            "country": weather_point["country"],
            "lat": weather_point["lat"],
            "lon": weather_point["lon"],
            "temperature": weather_point["temperature"],
            "humidity": humidity,
            "weather": self.wmo_code_to_description(code),
            "wind_speed": wind_speed,
            "cloud_cover": cloud_cover,
            "weather_score": round(weather_score, 1),
            "humidity_score": round(humidity_score, 1),
            "bonus": round(bonus, 1),
            "total_score": round(total_score, 1)
        }
    
    def analyze_all(self):
        """Tüm şehirler için puanları hesapla"""
        print("🎯 Roket fırlatma puanları hesaplanıyor...\n")
        
        self.scores = [self.calculate_rocket_score(weather) for weather in self.weather_data]
        
        # Puanlara göre sırala
        self.scores.sort(key=lambda x: x["total_score"], reverse=True)
        
        # Top 10 göster
        print("🏆 EN İYİ 10 KONUM:\n")
        print("-" * 95)
        for i, score in enumerate(self.scores[:10], 1):
            print(f"{i:2}. {score['name']:<18} | {score['country']:<14} | "
                  f"Puan: {score['total_score']:6.1f} | "
                  f"Nem: {score['humidity']:5.0f}% | "
                  f"{score['weather']}")
        print("-" * 95)
        
        return self.scores
    
    def get_color(self, score):
        """
        Puana göre renk belirle
        0-30: Kırmızı (kötü)
        30-60: Sarı (orta)
        60-80: Açık Yeşil (iyi)
        80-100: Yeşil (çok iyi)
        """
        if score >= 80:
            return "#2ecc71"  # Yeşil
        elif score >= 60:
            return "#90ee90"  # Açık Yeşil (limoncillo yeşili)
        elif score >= 30:
            return "#f1c40f"  # Sarı
        else:
            return "#e74c3c"  # Kırmızı
    
    def create_heatmap(self, output_file="rocket_weather_heatmap.html"):
        """Folium ile interaktif ısı haritası oluştur"""
        print(f"\n📍 İsı haritası oluşturuluyor...\n")
        
        # Dünya merkez noktası
        world_center = [20, 0]
        
        # Harita oluştur
        m = folium.Map(
            location=world_center,
            zoom_start=2,
            tiles="OpenStreetMap"
        )
        
        # Başlık ekle
        title_html = '''
        <div style="position: fixed; 
                    top: 10px; left: 60px; width: 420px; height: 140px; 
                    background-color: white; border:3px solid #2c3e50; z-index:9999; 
                    font-size:13px; padding:12px; border-radius:8px; font-weight: bold;
                    box-shadow: 0 2px 6px rgba(0,0,0,0.3);">
            <div style="color: #2c3e50; font-size: 14px; margin-bottom: 8px;">🚀 ROKET FIRALATMA HAVA DURUMU HAKANTESİ</div>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 12px; font-weight: normal;">
                <div><span style="background: #2ecc71; padding: 1px 4px; border-radius: 2px; color: white;">🟢 80-100</span> Mükemmel</div>
                <div><span style="background: #90ee90; padding: 1px 4px; border-radius: 2px;">🟢 60-79</span> İyi</div>
                <div><span style="background: #f1c40f; padding: 1px 4px; border-radius: 2px;">🟡 30-59</span> Orta</div>
                <div><span style="background: #e74c3c; padding: 1px 4px; border-radius: 2px; color: white;">🔴 0-29</span> Kötü</div>
            </div>
            <div style="margin-top: 8px; font-size: 11px; color: #7f8c8d; font-weight: normal;">
                ✓ Hava (0-90) + Nem (0-10) + Bonuslar = 0-100
            </div>
        </div>
        '''
        m.get_root().html.add_child(folium.Element(title_html))
        
        # Marker ekle ve ısı haritası verisi hazırla
        heat_data = []
        
        for score in self.scores:
            # Popup metni
            popup_text = f"""
            <div style="font-family: Arial; font-size: 12px; width: 280px;">
                <b style="font-size: 14px; color: #2c3e50;">{score['name']}, {score['country']}</b><br>
                <hr style="border: 1px solid #ecf0f1; margin: 5px 0;">
                <div style="background: #ecf0f1; padding: 8px; border-radius: 4px; margin: 5px 0;">
                    <b>📊 TOPLAM PUAN: {score['total_score']}/100</b><br>
                    <span style="color: #27ae60;">✓ Hava (0-90): {score['weather_score']}</span><br>
                    <span style="color: #2980b9;">✓ Nem (0-10): {score['humidity_score']}</span><br>
                    <span style="color: #8e44ad;">✓ Bonus/Malus: {score['bonus']:+.0f}</span>
                </div>
                <div style="margin: 8px 0; font-size: 11px;">
                    <div>🌡️  <b>Sıcaklık:</b> {score['temperature']:.1f}°C</div>
                    <div>💧 <b>Nem:</b> {score['humidity']:.0f}%</div>
                    <div>💨 <b>Rüzgar:</b> {score['wind_speed']:.1f} km/s</div>
                    <div>🌦️  <b>Hava:</b> {score['weather']}</div>
                </div>
            </div>
            """
            
            color = self.get_color(score['total_score'])
            
            # Spaceport kontrolü
            is_spaceport = score.get('type') == 'spaceport'
            radius = 15 if is_spaceport else 8
            marker_color = '#e74c3c' if is_spaceport else color
            weight = 3 if is_spaceport else 2
            
            folium.CircleMarker(
                location=[score['lat'], score['lon']],
                radius=radius,
                popup=folium.Popup(popup_text, max_width=300),
                color=marker_color,
                fill=True,
                fillColor=marker_color,
                fillOpacity=0.9 if is_spaceport else 0.8,
                weight=weight
            ).add_to(m)
            
            # Isı haritası için veri (spaceport'ları dahil et)
            heat_data.append([score['lat'], score['lon'], score['total_score'] / 100])
        
        # Isı kapmanı ekle
        if heat_data:
            HeatMap(heat_data, radius=25, blur=15, max_zoom=1).add_to(m)
        
        # Haritayı kaydet
        m.save(output_file)
        
        # HTML dosyasına Button ve Tarih ekle
        with open(output_file, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        button_code = '''<div style="position: fixed; top: 160px; left: 60px; width: 420px; z-index:9999; background: white; border: 3px solid #3498db; padding: 12px; border-radius: 8px; box-shadow: 0 2px 6px rgba(0,0,0,0.3);"><button onclick="location.reload()" style="width: 100%; padding: 10px; background: #3498db; color: white; border: none; border-radius: 5px; font-weight: bold; cursor: pointer; font-size: 14px;">🔄 VERİLERİ GÜNCELLE</button><div style="margin-top: 8px; font-size: 11px; text-align: center; color: #555;"><div>⏰ Son Güncelleme: <span id="lastTime" style="font-weight: bold; color: #3498db;">--:--</span></div><div style="color: #7f8c8d; margin-top: 4px;">(Otomatik: 10 dk)</div></div></div><script>function updateTime(){var now=new Date();var h=String(now.getHours()).padStart(2,"0");var m=String(now.getMinutes()).padStart(2,"0");var s=String(now.getSeconds()).padStart(2,"0");var d=now.toLocaleDateString("tr-TR");document.getElementById("lastTime").innerHTML=d+" "+h+":"+m+":"+s;}window.addEventListener("load",function(){updateTime();});</script>'''
        
        # <body> tag'ından hemen sonra ekle
        if '<body>' in html_content:
            html_content = html_content.replace('<body>', '<body>' + button_code)
        elif '</body>' in html_content:
            html_content = html_content.replace('</body>', button_code + '</body>')
        else:
            html_content = html_content.replace('</html>', button_code + '</html>')
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"✅ Harita başarıyla kaydedildi:")
        print(f"   📂 {output_file}")
        
        return output_file
    
    def create_statistics(self):
        """İstatistikler oluştur"""
        print("\n" + "="*70)
        print("📊 İSTATİSTİKLER")
        print("="*70 + "\n")
        
        df = pd.DataFrame(self.scores)
        
        print(f"Toplam Analiz Edilen Şehir:   {len(self.scores)}")
        print(f"Ortalama Puan:                {df['total_score'].mean():.2f}/100")
        
        best_city = df.loc[df['total_score'].idxmax()]
        print(f"En İyi Konum:                 {best_city['name']} ({best_city['country']}) - {best_city['total_score']:.1f}")
        
        worst_city = df.loc[df['total_score'].idxmin()]
        print(f"En Kötü Konum:                {worst_city['name']} ({worst_city['country']}) - {worst_city['total_score']:.1f}")
        
        print(f"Standart Sapma:               {df['total_score'].std():.2f}")
        print()
        
        excellent = len(df[df['total_score'] >= 80])
        good = len(df[(df['total_score'] >= 60) & (df['total_score'] < 80)])
        moderate = len(df[(df['total_score'] >= 30) & (df['total_score'] < 60)])
        poor = len(df[df['total_score'] < 30])
        
        print(f"🟢 Mükemmel (80-100):         {excellent} şehir  ({100*excellent/len(self.scores):.1f}%)")
        print(f"🟢 İyi (60-79):               {good} şehir  ({100*good/len(self.scores):.1f}%)")
        print(f"🟡 Orta (30-59):              {moderate} şehir  ({100*moderate/len(self.scores):.1f}%)")
        print(f"🔴 Kötü (0-29):               {poor} şehir  ({100*poor/len(self.scores):.1f}%)")
        print("\n" + "="*70)


    def save_scores_to_json(self, output_file="weather_scores.json"):
        """Puanları JSON dosyasına kaydet (10 dakikada bir güncelle için)"""
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(self.scores, f, ensure_ascii=False, indent=2)
        print(f"✅ Puanlar JSON'a kaydedildi: {output_file}")


def continuous_update(interval_minutes=10):
    """Hava durumu verilerini belirli aralıklarla güncelle"""
    print("\n" + "="*70)
    print("🚀 UZAY ROKETI OPTIMAL HAVA DURUMU HAKANTESİ - SÜRKLİ GÜNCELLEME")
    print("="*70 + "\n")
    
    analyzer = RocketWeatherAnalyzer()
    
    try:
        # Şehirleri yükle
        analyzer.load_cities()
        
        update_count = 0
        while True:
            update_count += 1
            print(f"\n📡 GÜNCELLEME #{update_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("-" * 70)
            
            # Hava durumu verisi çek
            analyzer.weather_data = []
            analyzer.fetch_weather()
            
            if len(analyzer.weather_data) == 0:
                print("❌ Hava durumu verisi alınamadı!")
                print(f"⏳ {interval_minutes} dakika sonra yeniden denenecek...")
                time.sleep(interval_minutes * 60)
                continue
            
            # Puanları analiz et
            analyzer.scores = []
            analyzer.analyze_all()
            
            # JSON'a kaydet
            analyzer.save_scores_to_json()
            
            # ⭐ Harita da yeniden oluştur (güncel popup'larla)
            print("\n🗺️  Harita yeniden oluşturuluyor (güncel verilerle)...")
            analyzer.create_heatmap()
            
            print(f"\n⏳ Sonraki güncelleme: {interval_minutes} dakika sonra...")
            time.sleep(interval_minutes * 60)
            
    except KeyboardInterrupt:
        print("\n\n⚠️  Program kullanıcı tarafından durduruldu.")
        print(f"✅ Toplam {update_count} güncelleme yapıldı.")
    except Exception as e:
        print(f"\n❌ Hata: {str(e)}")
        import traceback
        traceback.print_exc()


def main():
    """Ana program"""
    print("\n" + "="*70)
    print("🚀 UZAY ROKETI OPTIMAL HAVA DURUMU HAKANTESİ")
    print("="*70 + "\n")
    
    analyzer = RocketWeatherAnalyzer()
    
    try:
        # Şehirleri yükle
        analyzer.load_cities()
        
        # Hava durumu verisi çek
        analyzer.fetch_weather()
        
        if len(analyzer.weather_data) == 0:
            print("❌ Hava durumu verisi alınamadı! Lütfen internet bağlantınızı kontrol edin.")
            return
        
        # Puanları analiz et
        analyzer.analyze_all()
        
        # İstatistikler
        analyzer.create_statistics()
        
        # Harita oluştur
        analyzer.create_heatmap()
        
        # JSON'a kaydet (illk kez)
        analyzer.save_scores_to_json()
        
        print("\n✅ İLK HARITA OLUŞTURULDU!")
        print("   📂 Dosya: rocket_weather_heatmap.html")
        print("   📊 Veriler: weather_scores.json")
        print("\n🔄 Sürekli güncelleme başlatılıyor (10 dakika aralığı)...")
        print("="*70 + "\n")
        
        # Sürekli güncelle
        continuous_update(interval_minutes=10)
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Program kullanıcı tarafından durduruldu.")
    except Exception as e:
        print(f"\n❌ Hata: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
