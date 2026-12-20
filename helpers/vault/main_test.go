package main

import (
	"bytes"
	"crypto/rand"
	"encoding/hex"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func random() string {
	var b [20]byte
	if _, err := rand.Read(b[:]); err != nil {
		panic("random")
	}
	return hex.EncodeToString(b[:])
}
func TestLifecycle(t *testing.T) {
	d := filepath.Join(t.TempDir(), "vault")
	pw, secret := random(), random()
	path := filepath.Join(d, "vault.age")
	run := func(op, input string, preview, success bool) string {
		t.Helper()
		out, err := execute(d, op, "demo", preview, strings.NewReader(input+"\n"))
		if (err == nil) != success || strings.Contains(out, secret) || strings.Contains(out, pw) {
			t.Fatalf("%s unexpected outcome: %v", op, err)
		}
		return out
	}
	if run("status", "", false, true) != "missing" {
		t.Fatal("status")
	}
	run("init", "", true, true)
	if _, err := os.Stat(d); !os.IsNotExist(err) {
		t.Fatal("preview wrote data")
	}
	run("init", pw+"\nwrong", false, false)
	run("init", pw+"\n"+pw, false, true)
	run("init", pw+"\n"+pw, false, false)
	run("add", pw+"\n測試\n"+secret, false, true)
	run("add", pw, true, false)
	run("test", random(), false, false)
	run("backup", pw, false, true)
	run("backup", pw, false, false)
	run("restore", pw+"\n"+pw, true, true)
	data, err := readFile(path)
	if err != nil || bytes.Contains(data, []byte(secret)) || bytes.Contains(data, []byte(pw)) {
		t.Fatal("private data")
	}
	run("edit", pw+"\nuser\n"+random(), false, true)
	run("delete", pw, false, true)
	run("restore", pw+"\n"+random(), false, false)
	if run("list", pw, false, true) != "" {
		t.Fatal("failed restore changed data")
	}
	run("restore", pw+"\n"+pw, false, true)
	if run("list", pw, false, true) != "demo" {
		t.Fatal("restore")
	}
	data[len(data)-1] ^= 1
	if err := os.WriteFile(filepath.Join(d, "backup-demo.age"), data, 0600); err != nil {
		t.Fatal(err)
	}
	run("restore", pw+"\n"+pw, false, false)
	run("test", pw, false, true)
	if err := os.Mkdir(filepath.Join(d, ".write-lock"), 0700); err != nil {
		t.Fatal(err)
	}
	run("delete", pw, false, false)
}
func TestReject(t *testing.T) {
	d := filepath.Join(t.TempDir(), "vault")
	if err := createPrivate(d); err != nil {
		t.Fatal(err)
	}
	if _, err := execute(d, "init", "../demo", false, strings.NewReader("")); err == nil {
		t.Fatal("id")
	}
	if _, err := openVault([]byte("invalid"), random()); err == nil {
		t.Fatal("invalid file")
	}
}
