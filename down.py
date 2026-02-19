import yt_dlp
import sys
import subprocess
import os

# 환경변수 PATH 설정 (node, ffmpeg 등을 찾기 위함)
def fixPath():
    paths = ["/opt/homebrew/bin", "/usr/local/bin"]
    # 현재 실행 중인 node 경로 자동 추가
    try:
        nodePath = subprocess.check_output(['which', 'node']).decode('utf-8').strip()
        nodeDir = os.path.dirname(nodePath)
        if nodeDir not in paths:
            paths.append(nodeDir)
    except:
        pass
    
    for path in paths:
        if os.path.exists(path) and path not in os.environ["PATH"]:
            os.environ["PATH"] = path + os.pathsep + os.environ["PATH"]

fixPath()

def getClipboardUrl():
    try:
        content = subprocess.check_output('pbpaste', shell=True).decode('utf-8').strip()
        if content.startswith('https') and ('youtube.com' in content or 'youtu.be' in content):
            content = content.split("&")[0] # & 뒤에 붙는 매개변수 제거
            return content
    except Exception:
        pass
    return None

def getActiveBrowserUrl():
    # 시도할 브라우저 목록과 대응하는 AppleScript
    browsers = {
        "Safari": 'tell application "Safari" to return URL of front document',
        "Google Chrome": 'tell application "Google Chrome" to return URL of active tab of front window',
        "Brave Browser": 'tell application "Brave Browser" to return URL of active tab of front window'
    }

    for browser, script in browsers.items():
        try:
            # 브라우저가 실행 중인지 확인
            checkRunning = f'application "{browser}" is running'
            isRunning = subprocess.check_output(['osascript', '-e', checkRunning]).decode('utf-8').strip()
            
            if isRunning == "true":
                # URL 가져오기
                url = subprocess.check_output(['osascript', '-e', script]).decode('utf-8').strip()
                if url and ('youtube.com' in url or 'youtu.be' in url):
                    url = url.split("&")[0]
                    print(f"[{browser}] 활성 탭에서 URL을 찾았습니다: {url}")
                    return url
        except Exception:
            continue
    return None

def downloadVideo(url, resolution=1080):
    return _downloadMedia(url, resolution, isAudio=False)

def downloadAudio(url, bitRate=320):
    return _downloadMedia(url, bitRate, isAudio=True)

def _downloadMedia(url, specification, isAudio=False):

    # 공통 기본 옵션
    if isAudio:
        outTmpl = '%(title)s.%(ext)s'
        targetExt = "mp3"
    else:
        outTmpl = '%(title)s_%(height)sp.%(ext)s'
        targetExt = "mp4"

    if not isAudio:
        try:
            specification = int(specification)
        except ValueError:
            specification = 1080

        print(f"동영상 URL: {url}")
        print(f"해상도: {specification}p (최소 1080p)")
        
        if specification < 1080:
            print(f"실패: {specification}p는 최소 요구 해상도(1080p)보다 낮습니다.")
            return
    else:
        print(f"오디오(MP3) 다운로드 URL: {url}")

    print(f"다운로드를 시작합니다...")
   
    commonOpts = {
        'outtmpl': outTmpl,
        'nocheckcertificate': True,
        'quiet': False,
        'no_warnings': False,
        'logger': None,
        'progress_hooks': [lambda d: print(f"상태: {d['status']}, 속도: {d.get('_speed_str', 'N/A')}, 남은시간: {d.get('_eta_str', 'N/A')}") if d['status'] == 'downloading' else None],
        'cachedir': False,
        'continuedl': True,
        'retries': 20,
        'fragment_retries': 20,
        'concurrent_fragment_downloads': 10,
        'skip_unavailable_fragments': True,
        'socket_timeout': 30,
        'prefer_ffmpeg': True,
        'http_chunk_size': 10485760,
        'noplaylist': True,
        'javascript_executor': 'node',
        'remote_components': ['ejs:github'],
        'referer': 'https://www.youtube.com/',
        'http_headers': {
            'Accept': '*/*',
            'Accept-Language': 'ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7',
        },
        'extractor_args': {
            'youtube': {
                'player_js_version': ['actual'],
                'player_client': ['web', 'mweb', 'ios', 'android'],
            }
        },
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    }

    if isAudio:
        commonOpts.update({
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': specification,
            }],
        })
    else:
        commonOpts['merge_output_format'] = 'mp4'

    success = False
    lastError = None

    # 시도할 설정 조합 정의
    configs = []
    
    # 1. 브라우저 쿠키 활용 전략
    for browser in ['chrome', 'safari', 'firefox', 'edge']:
        configs.append({
            'name': f'{browser.capitalize()} Cookies + Web',
            'opts': {
                'cookiesfrombrowser': (browser,),
                'extractor_args': {
                    'youtube': {
                        'player_client': ['web', 'tv'],
                        'player_js_version': ['actual']
                    }
                },
            }
        })
        
        if browser == 'chrome':
            configs.append({
                'name': 'Chrome Cookies + Android',
                'opts': {
                    'cookiesfrombrowser': ('chrome',),
                    'extractor_args': {
                        'youtube': {
                            'player_client': ['android', 'ios'],
                            'player_js_version': ['actual']
                        }
                    },
                }
            })

    # 2. 모바일 및 VR 전략
    configs.append({
        'name': 'Mobile/VR Strategy',
        'opts': {
            'extractor_args': {
                'youtube': {
                    'player_client': ['mweb', 'android_vr', 'ios'],
                    'player_js_version': ['actual']
                }
            },
        }
    })

    # 3. TV 및 임베디드 전략
    configs.append({
        'name': 'Embedded Strategy',
        'opts': {
            'extractor_args': {
                'youtube': {
                    'player_client': ['tv_embedded', 'web_embedded', 'ios'],
                    'player_js_version': ['actual']
                }
            },
        }
    })

    # 4. TV 및 특수 클라이언트 전략
    configs.append({
        'name': 'TV Strategy',
        'opts': {
            'extractor_args': {
                'youtube': {
                    'player_client': ['tv', 'web_creator', 'android_vr'],
                    'player_js_version': ['actual']
                }
            },
        }
    })

    # 5. 대체(Fallback) 전략
    fallbackOpts = {
        'extractor_args': {
            'youtube': {
                'player_client': ['web', 'mweb', 'tv'],
            }
        }
    }
    
    if not isAudio:
        fallbackOpts['format'] = 'best[height>=1080]'

    configs.append({
        'name': 'Fallback Strategy',
        'opts': fallbackOpts
    })

    for config in configs:
        if success:
            break

        print(f"\n# {config['name']} 정책으로 다운로드 시도...")
        ydlOpts = commonOpts.copy()
        
        # 옵션 병합
        if 'opts' in config:
            for k, v in config['opts'].items():
                if k == 'extractor_args' and k in ydlOpts:
                    for extractor, args in v.items():
                        if extractor in ydlOpts['extractor_args']:
                            ydlOpts['extractor_args'][extractor].update(args)
                        else:
                            ydlOpts['extractor_args'][extractor] = args
                else:
                    ydlOpts[k] = v
        
        if not isAudio and 'format' not in ydlOpts:
            ydlOpts['format'] = (
                f'bestvideo[height<={resolution}][height>=1080]+bestaudio/'
                f'bestvideo[height>=1080]+bestaudio/'
                f'best[height<={resolution}][height>=1080]/'
                f'best[height>=1080]'
            )
        
        try:
            with yt_dlp.YoutubeDL(ydlOpts) as ydl:
                # 1. 정보 추출
                infoDict = ydl.extract_info(url, download=False)
                expectedFilename = ydl.prepare_filename(infoDict)
                
                # 최종 예상 파일명
                targetFile = os.path.splitext(expectedFilename)[0] + "." + targetExt
                
                # 이미 파일이 완성되어 있는지 확인
                if os.path.exists(targetFile) and os.path.getsize(targetFile) > 0:
                    print(f"이미 파일이 존재합니다: {targetFile}")
                    success = True
                    break

                # 2. 다운로드 실행
                print(f"대상 파일: {targetFile}")
                errorCode = ydl.download([url])
                
                # 최종 파일 확인
                if os.path.exists(targetFile) and os.path.getsize(targetFile) > 0:
                    print(f"성공: {config['name']} 설정으로 다운로드 완료!")
                    success = True
                    break
                elif errorCode == 0:
                    actualFile = ydl.prepare_filename(infoDict)
                    if os.path.exists(actualFile):
                        print(f"성공: {config['name']} 설정으로 다운로드 완료 ({actualFile})")
                        success = True
                        break
                    
        except Exception as e:
            lastError = str(e)
            if "already been downloaded" in lastError.lower():
                success = True
                break
            if any(msg in lastError for msg in ["Browser not found", "Could not find profile", "Profile not found", "cookies database"]):
                continue
            pass
            
    if not success:
        print(f"\n# 모든 다운로드 전략이 실패했습니다.")
        if lastError:
            errMsg = lastError.split('\n')[0]
            print(f"마지막 시도 에러: {errMsg[:200]}")
        print(f"다운로드에 실패했습니다.")

if __name__ == "__main__":
    url = None
    resolution = None
    bitRate = None 
    type = None 

    if len(sys.argv) > 1:
        if sys.argv[1].lower() == 'mp3':
            type = 'mp3'
            if len(sys.argv) > 2:
                url = sys.argv[2]
            if len(sys.argv) > 3:
                bitRate = sys.argv[3]
                
        else:
            type = 'mp4'
            url = sys.argv[1]
            if len(sys.argv) > 2:
                resolution = sys.argv[2]

    if not url:
        url = getClipboardUrl()
        if url:
            print(f"클립보드에서 URL을 찾았습니다: {url}")
        else:
            url = getActiveBrowserUrl()
            
        if not url:
            print("성공: 클립보드 또는 브라우저에서 YouTube URL을 찾지 못했습니다.")
            sys.exit(1)

    if type == 'mp3':
        downloadAudio(url, bitRate)
    else:
        downloadVideo(url, resolution)
