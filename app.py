from flask import Flask, render_template, request, send_file, jsonify
import yt_dlp
import os
import time
import glob

app = Flask(__name__)

def cleanup_old_files(directory='downloads', max_age_minutes=60):
    """
    Удаляет все файлы в указанной папке, которые старше max_age_minutes.
    """
    if not os.path.exists(directory):
        return
        
    now = time.time()
    max_age_seconds = max_age_minutes * 60

    # Проходимся по всем файлам в папке
    for filepath in glob.glob(f"{directory}/*"):
        if os.path.isfile(filepath):
            # Проверяем время последнего изменения файла
            file_age = now - os.path.getmtime(filepath)
            if file_age > max_age_seconds:
                try:
                    os.remove(filepath)
                    print(f"🗑️ Удален старый файл: {filepath}")
                except Exception as e:
                    print(f"⚠️ Не удалось удалить {filepath}: {e}")
                    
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
            
            # Словарь для группировки уникальных разрешений (1080p, 720p и т.д.)
            resolutions = {}
            
            for f in info.get('formats', []):
                # Нас интересует только видео
                if f.get('vcodec') != 'none':
                    height = f.get('height')
                    if not height:
                        continue # Пропускаем форматы без указания высоты
                    
                    # Если формат без звука, добавляем '+bestaudio' для склейки через FFmpeg
                    if f.get('acodec') == 'none':
                        format_id = f"{f['format_id']}+bestaudio"
                    else:
                        format_id = f['format_id']
                        
                    size_bytes = f.get('filesize') or f.get('filesize_approx')
                    size_mb = f"{round(size_bytes / (1024 * 1024), 1)} МБ" if size_bytes else "Размер неизвестен"
                    
                    # Сохраняем в словарь (перезаписывая более старые дубликаты для того же качества)
                    resolutions[height] = {
                        'format_id': format_id,
                        'resolution': f"{height}p",
                        'ext': 'mp4', # Указываем mp4, так как будем конвертировать в него
                        'size': size_mb
                    }
            
            # Сортируем от лучшего качества к худшему (по ключу высоты, например от 1080 к 360)
            formats_data = []
            for height in sorted(resolutions.keys(), reverse=True):
                formats_data.append(resolutions[height])
            
            return jsonify({
                'title': info.get('title'),
                'thumbnail': info.get('thumbnail'),
                'formats': formats_data
            })
            
    except Exception as e:
        return jsonify({'error': f'Ошибка: {str(e)}'}), 500

@app.route('/download', methods=['POST'])
def download():
    url = request.form.get('url')
    format_id = request.form.get('format_id')

    if not url or not format_id:
        return "Ошибка данных", 400

    ydl_opts = {
        'format': format_id, # Сюда прилетит либо просто '18', либо '137+bestaudio'
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'restrictfilenames': False,
        'noplaylist': True,
        'merge_output_format': 'mp4' # Команда для FFmpeg склеить все в mp4
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            # При использовании merge_output_format расширение файла может измениться на .mp4
            # Заменяем расширение в пути файла, если оно поменялось
            base, _ = os.path.splitext(filename)
            mp4_filename = f"{base}.mp4"
            
            if os.path.exists(mp4_filename):
                filename = mp4_filename

            return send_file(filename, as_attachment=True)
            
    except Exception as e:
        return f"Произошла ошибка при скачивании: {str(e)}", 500

if __name__ == '__main__':
    if not os.path.exists('downloads'):
        os.makedirs('downloads')
    app.run(debug=True, port=5000)