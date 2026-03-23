import urllib.request
import json
import ssl
from concurrent.futures import ThreadPoolExecutor

def fetch_chunk(i, ctx):
    url = f"https://raw.githubusercontent.com/zapret-info/z-i/master/dump-{i:02d}.csv"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    local_domains = set()
    try:
        with urllib.request.urlopen(req, context=ctx) as response:
            for line in response:
                line = line.decode('utf-8', errors='ignore').strip()
                if not line or line.startswith('Updated'):
                    continue
                parts = line.split(';')
                if len(parts) > 1:
                    domain = parts[1].strip()
                    if domain and '*' not in domain and '.' in domain:
                        local_domains.add(domain)
        return local_domains
    except Exception as e:
        return None

def main():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    domains = set()
    print("Downloading RKN domains list from zapret-info Github in chunks...")
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {executor.submit(fetch_chunk, i, ctx): i for i in range(25)}
        for future in futures:
            result = future.result()
            if result is not None:
                domains.update(result)
                print(f"Chunk {futures[future]} loaded {len(result)} domains.")
            else:
                pass # Probably 404

    print(f"Loaded {len(domains)} pure domains in total.")
    if len(domains) > 0:
        # Save to JSON
        with open("rkn_blacklist.json", "w", encoding="utf-8") as f:
            json.dump(list(domains), f)
        print("Saved to rkn_blacklist.json")
    else:
        print("Failed to download any domains.")

if __name__ == "__main__":
    main()
