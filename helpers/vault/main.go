package main

import (
	"bytes"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

func execute(dir, op, id string, preview bool, input io.Reader) (string, error) {
	if !filepath.IsAbs(dir) || !identifier.MatchString(id) {
		return "", invalid
	}
	path := filepath.Join(dir, "vault.age")
	backup := filepath.Join(dir, "backup-"+id+".age")
	if _, err := os.Lstat(dir); os.IsNotExist(err) {
		if op == "status" {
			return "missing", nil
		}
		if op != "init" {
			return "", invalid
		}
		if preview {
			return "preview", nil
		}
		if err = createPrivate(dir); err != nil {
			return "", err
		}
	}
	if err := private(dir, true); err != nil {
		return "", err
	}
	if op == "status" {
		present, err := exists(path)
		if err != nil {
			return "", err
		}
		if present {
			return "locked", nil
		}
		return "missing", nil
	}
	if !preview && op != "list" && op != "test" {
		lock := filepath.Join(dir, ".write-lock")
		if err := os.Mkdir(lock, 0700); err != nil {
			return "", err
		}
		defer os.Remove(lock)
	}
	present, err := exists(path)
	if err != nil || op == "init" && present || !present && op != "init" && op != "restore" {
		return "", invalid
	}
	if op == "backup" || op == "restore" {
		found, err := exists(backup)
		if err != nil || found != (op == "restore") {
			return "", invalid
		}
	}
	if op == "init" && preview {
		return "preview", nil
	}
	raw, err := io.ReadAll(io.LimitReader(input, 65537))
	if err != nil || len(raw) > 65536 || !bytes.HasSuffix(raw, []byte{'\n'}) {
		return "", invalid
	}
	defer clear(raw)
	fields := strings.Split(strings.TrimSuffix(string(raw), "\n"), "\n")
	for _, s := range fields {
		if !valid(s) {
			return "", invalid
		}
	}
	password := fields[0]
	v := vault{Version: 1, Entries: map[string]entry{}}
	var cipher []byte
	if present {
		cipher, err = readFile(path)
		if err != nil {
			return "", err
		}
		v, err = openVault(cipher, password)
		if err != nil {
			return "", err
		}
	}
	_, found := v.Entries[id]
	switch op {
	case "init":
		if len(fields) != 2 || fields[1] != password {
			return "", invalid
		}
	case "restore":
		if present {
			if len(fields) != 2 {
				return "", invalid
			}
			password = fields[1]
		} else if len(fields) != 1 {
			return "", invalid
		}
		cipher, err = readFile(backup)
		if err != nil {
			return "", err
		}
		// 外部備份可能不是有效密文，先驗證再建立任何暫存檔。
		if _, err = openVault(cipher, password); err != nil {
			return "", err
		}
		if preview {
			return "preview", nil
		}
		return "restored", publish(path, cipher, password, present)
	case "backup":
		if preview {
			return "preview", nil
		}
		return "backed-up", publish(backup, cipher, password, false)
	case "list":
		ids := make([]string, 0, len(v.Entries))
		for key := range v.Entries {
			ids = append(ids, key)
		}
		sort.Strings(ids)
		return strings.Join(ids, "\n"), nil
	case "test":
		if !found {
			return "", invalid
		}
		return "ok", nil
	case "add", "edit", "delete":
		if found == (op == "add") {
			return "", invalid
		}
		if preview {
			return "preview", nil
		}
		if op == "delete" {
			delete(v.Entries, id)
		} else {
			if len(fields) != 3 {
				return "", invalid
			}
			v.Entries[id] = entry{fields[1], fields[2]}
		}
	default:
		return "", invalid
	}
	cipher, err = seal(v, password)
	if err != nil {
		return "", err
	}
	return "ok", publish(path, cipher, password, present)
}

func main() {
	if len(os.Args) != 4 || (os.Args[3] != "0" && os.Args[3] != "1") {
		os.Exit(2)
	}
	dir := os.Getenv("BMCMGR_VAULT_DIR")
	if dir == "" {
		exe, err := os.Executable()
		if err != nil {
			os.Exit(9)
		}
		dir = filepath.Join(filepath.Dir(exe), "..", ".bmcmgr-vault")
	}
	out, err := execute(dir, os.Args[1], os.Args[2], os.Args[3] == "1", os.Stdin)
	if err != nil {
		os.Exit(9)
	}
	fmt.Println(out)
}
