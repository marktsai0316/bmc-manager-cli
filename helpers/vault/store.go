package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"filippo.io/age"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"unicode/utf8"
)

const maxSize = 8 << 20

var invalid = errors.New("vault unavailable")
var identifier = regexp.MustCompile("^[a-z0-9][a-z0-9_-]{0,63}$")

type entry struct {
	User     string `json:"user"`
	Password string `json:"password"`
}
type vault struct {
	Version int              `json:"version"`
	Entries map[string]entry `json:"credentials"`
}

func valid(s string) bool {
	return len(s) > 0 && len(s) <= 16384 && utf8.ValidString(s) && !bytes.ContainsAny([]byte(s), "\r\n\x00")
}

func seal(v vault, password string) ([]byte, error) {
	recipient, err := age.NewScryptRecipient(password)
	if err != nil {
		return nil, err
	}
	var buf bytes.Buffer
	writer, err := age.Encrypt(&buf, recipient)
	if err != nil {
		return nil, err
	}
	if err = json.NewEncoder(writer).Encode(v); err != nil {
		return nil, err
	}
	if err = writer.Close(); err != nil {
		return nil, err
	}
	return buf.Bytes(), nil
}

func openVault(cipher []byte, password string) (vault, error) {
	var v vault
	if !valid(password) || len(cipher) > maxSize {
		return v, invalid
	}
	identity, err := age.NewScryptIdentity(password)
	if err != nil {
		return v, err
	}
	identity.SetMaxWorkFactor(18)
	reader, err := age.Decrypt(bytes.NewReader(cipher), identity)
	if err != nil {
		return v, err
	}
	// 必須讀至 EOF 驗證完整內容，才可解析或輸出。
	plain, err := io.ReadAll(io.LimitReader(reader, maxSize+1))
	if err != nil || len(plain) > maxSize {
		return v, invalid
	}
	defer clear(plain)
	if json.Unmarshal(plain, &v) != nil || v.Version != 1 || v.Entries == nil {
		return vault{}, invalid
	}
	canonical, err := json.Marshal(v)
	if err != nil || !bytes.Equal(bytes.TrimSpace(plain), canonical) {
		return vault{}, invalid
	}
	for id, e := range v.Entries {
		if !identifier.MatchString(id) || !valid(e.User) || !valid(e.Password) {
			return vault{}, invalid
		}
	}
	return v, nil
}

func exists(path string) (bool, error) {
	_, err := os.Lstat(path)
	if errors.Is(err, os.ErrNotExist) {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	return true, private(path, false)
}

func readFile(path string) ([]byte, error) {
	if err := private(path, false); err != nil {
		return nil, err
	}
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	buf, err := io.ReadAll(io.LimitReader(f, maxSize+1))
	if err != nil || len(buf) > maxSize {
		return nil, invalid
	}
	return buf, nil
}

// 私有目錄內只寫密文，再讀回驗證，最後才替換目的檔。
func publish(path string, cipher []byte, password string, replace bool) error {
	if len(cipher) > maxSize {
		return invalid
	}
	file, err := os.CreateTemp(filepath.Dir(path), ".vault-*.tmp")
	if err != nil {
		return err
	}
	temp := file.Name()
	defer os.Remove(temp)
	_, err = file.Write(cipher)
	if err == nil {
		err = file.Sync()
	}
	closeErr := file.Close()
	if err != nil || closeErr != nil {
		return invalid
	}
	stored, err := readFile(temp)
	if err != nil || !bytes.Equal(stored, cipher) {
		return invalid
	}
	if _, err = openVault(stored, password); err != nil {
		return err
	}
	if !replace {
		return os.Link(temp, path)
	}
	return os.Rename(temp, path)
}

func private(path string, dir bool) error {
	info, err := os.Lstat(path)
	if err != nil {
		return err
	}
	if (dir && !info.IsDir()) || (!dir && !info.Mode().IsRegular()) || info.Mode()&os.ModeSymlink != 0 {
		return invalid
	}
	return checkPermissions(path, info)
}
