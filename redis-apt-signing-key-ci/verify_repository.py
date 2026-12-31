import argparse, subprocess, tempfile
from pathlib import Path
from urllib.request import Request, urlopen
from shutil import copyfile
EXPECTED="7D18B3118601AE8E7164060C1DAFBC586C45B649"
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--gpg",default="gpg");ap.add_argument("--gpgv",default="gpgv");ap.add_argument("--key-file",type=Path);ap.add_argument("--index-file",type=Path);a=ap.parse_args()
    if bool(a.key_file)!=bool(a.index_file):ap.error("Provide both local files or neither")
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp);(p/"gnupg").mkdir()
        if a.key_file:
            copyfile(a.key_file,p/"redis.asc");copyfile(a.index_file,p/"InRelease")
        else:
            for name,url in [("redis.asc","https://packages.redis.io/keys/deb"),("InRelease","https://packages.redis.io/deb/dists/bookworm/InRelease")]:
                with urlopen(Request(url,headers={"User-Agent":"StackNoted package signature verification"}),timeout=30) as r:(p/name).write_bytes(r.read())
        show=subprocess.run([a.gpg,"--homedir","gnupg","--batch","--with-colons","--show-keys","redis.asc"],cwd=p,capture_output=True,text=True,check=True)
        first=next(x.split(":")[9] for x in show.stdout.splitlines() if x.startswith("fpr:"))
        if first!=EXPECTED:raise ValueError("Unexpected Redis fingerprint")
        subprocess.run([a.gpg,"--homedir","gnupg","--batch","--dearmor","-o","redis.gpg","redis.asc"],cwd=p,check=True)
        subprocess.run([a.gpgv,"--homedir","gnupg","--keyring","./redis.gpg","InRelease"],cwd=p,check=True)
        print("Verified fingerprint and repository metadata:", first)
if __name__=="__main__": main()
