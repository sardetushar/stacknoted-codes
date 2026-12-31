(
    set -eu
    key_dir=$(mktemp -d)
    trap 'rm -f "$key_dir/redis.asc" "$key_dir/key-info" "$key_dir/redis.gpg"; rmdir "$key_dir"' 0
    curl -fsSL https://packages.redis.io/keys/deb -o "$key_dir/redis.asc"
    gpg --batch --with-colons --show-keys "$key_dir/redis.asc" > "$key_dir/key-info"
    fingerprints=$(awk -F: '$1=="pub"{want=1; next} want && $1=="fpr"{print $10; want=0}' "$key_dir/key-info")
    if [ "$fingerprints" != "7D18B3118601AE8E7164060C1DAFBC586C45B649" ]; then
        echo "Unexpected Redis signing key" >&2
        exit 1
    fi
    gpg --batch --dearmor -o "$key_dir/redis.gpg" "$key_dir/redis.asc"
    sudo install -m 0644 "$key_dir/redis.gpg" /usr/share/keyrings/redis-archive-keyring.gpg
    sudo apt-get -o APT::Update::Error-Mode=any update
)
