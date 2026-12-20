package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestRefuseSharedOrLinkedDirectory(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "store")
	if err := createPrivate(dir); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink(dir, dir+"-link"); err != nil {
		t.Fatal(err)
	}
	if private(dir+"-link", true) == nil {
		t.Fatal("symlink")
	}
	if err := os.Chmod(dir, 0755); err != nil {
		t.Fatal(err)
	}
	if private(dir, true) == nil {
		t.Fatal("shared directory")
	}
}
