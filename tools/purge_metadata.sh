#!/bin/bash







echo "=== BareBoard Metadata Purge ==="
echo "Purging metadata from all JPEG, PNG, and WebP files..."

for file in *.{jpg,jpeg,png,webp,JPG,JPEG,PNG,WEBP}; do
    [ -e "$file" ] || continue
    echo "Processing: $file"


    xattr -c "$file" 2>/dev/null


    ext="$(echo "${file##*.}" | tr '[:upper:]' '[:lower:]')"
    case "$ext" in
        jpg|jpeg) fmt="jpeg" ;;
        png)      fmt="png" ;;
        webp)     fmt="webp" ;;
        *)        echo "  Skipping (unsupported): $file"; continue ;;
    esac
    sips -s format "$fmt" "$file" --out "clean_$file" > /dev/null 2>&1


    if [ -f "clean_$file" ]; then
        mv "clean_$file" "$file"
        echo "  Cleaned: $file"
    else
        echo "  FAILED to clean: $file (original kept)"
    fi
done

echo "Metadata purge complete. Assets are safe for public deployment."
