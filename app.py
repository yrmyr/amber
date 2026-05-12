from flask import Flask, render_template, request, send_file, jsonify
import yt_dlp
import os
import time
import glob

app = Flask(__name__)

def cleanup_old_files(directory='downloads', max_age_minutes=60):
    """Удаляет скачанные файлы старше max_age_minutes"""
    if not os.path.exists(directory):
        return
    now = time.time()
    max_age_seconds = max_age_minutes * 60
    for filepath in glob.glob(f"{directory}/*"):
        if os.path.isfile(filepath):
            file_age = now - os.path.getmtime(filepath)
            if file_age > max_age_seconds:
                try:
                    os.remove(filepath)
                    print(f"Удален старый файл: {filepath}")
                except Exception as e:
                    print(f"Не удалось удалить {filepath}: {e}")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get_info', methods=['POST'])
def get_info():
    data = request.get_json()
    url = data.get('url')
    
    if not url:
        return jsonify({'error': 'Ссылка не указана'}), 400

    ydl_opts = {'quiet': True, 'noplaylist': True}

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            resolutions = {}
            
            for f in info.get('formats', []):
                # РЕШЕНИЕ ПРОБЛЕМЫ СО ЗВУКОМ: 
                # Берем ТОЛЬКО видео в формате mp4 (h264 кодек), так как webm Windows тоже не любит
                if f.get('vcodec') != 'none' and f.get('ext') == 'mp4':
                    height = f.get('height')
                    if not height:
                        continue 
                    
                    if f.get('acodec') == 'none':
                        # РЕШЕНИЕ ПРОБЛЕМЫ СО ЗВУКОМ:
                        # Принудительно скачиваем звук в формате m4a (совместим с Windows Player)
                        format_id = f"{f['format_id']}+bestaudio[ext=m4a]"
                    else:
                        format_id = f['format_id']
                        
                    size_bytes = f.get('filesize') or f.get('filesize_approx')
                    size_mb = f"{round(size_bytes / (1024 * 1024), 1)} МБ" if size_bytes else "Размер неизвестен"
                    
                    resolutions[height] = {
                        'format_id': format_id,
                        'resolution': f"{height}p",
                        'ext': 'mp4',
                        'size': size_mb
                    }
            
            formats_data = []
            for height in sorted(resolutions.keys(), reverse=True):
                formats_data.append(resolutions[height])
            
            # НОВАЯ ФИЧА: ДОБАВЛЯЕМ ВАРИАНТ MP3 НА САМОЕ ВЕРХНЕЕ МЕСТО
            formats_data.insert(0, {
                'format_id': 'mp3',
                'resolution': '🎵 Только звук (MP3)',
                'ext': 'mp3',
                'size': 'Лучшее качество (192kbps)'
            })
            
            return jsonify({
                'title': info.get('title'),
                'thumbnail': info.get('thumbnail'),
                'formats': formats_data
            })
            
    except Exception as e:
        return jsonify({'error': f'Ошибка: {str(e)}'}), 500

@app.route('/download', methods=['POST'])
def download():
    # Чистим сервер от старых файлов перед каждым скачиванием
    cleanup_old_files('downloads', max_age_minutes=60)
    
    url = request.form.get('url')
    format_id = request.form.get('format_id')

    if not url or not format_id:
        return "Ошибка данных", 400

    # Если пользователь выбрал MP3
    if format_id == 'mp3':
        ydl_opts = {
            'format': 'bestaudio/best', # Качаем лучшее аудио
            'outtmpl': 'downloads/%(title)s.%(ext)s',
            'restrictfilenames': False,
            'noplaylist': True,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3', # Заставляем FFmpeg сделать MP3
                'preferredquality': '192',
            }],
        }
    # Если пользователь выбрал Видео
    else:
        ydl_opts = {
            'format': format_id, 
            'outtmpl': 'downloads/%(title)s.%(ext)s',
            'restrictfilenames': False,
            'noplaylist': True,
            'merge_output_format': 'mp4' 
        }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            
            # Определяем финальное имя файла
            base, _ = os.path.splitext(filename)
            if format_id == 'mp3':
                final_filename = f"{base}.mp3"
            else:
                final_filename = f"{base}.mp4"
            
            # Если FFmpeg успешно изменил расширение файла, используем его
            if os.path.exists(final_filename):
                filename = final_filename

            return send_file(filename, as_attachment=True)
            
    except Exception as e:
        return f"Произошла ошибка при скачивании: {str(e)}", 500

if __name__ == '__main__':
    if not os.path.exists('downloads'):
        os.makedirs('downloads')
    app.run(debug=True, port=5000)