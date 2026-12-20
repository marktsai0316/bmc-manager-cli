package main

import (
	"os"
	"syscall"
)

func createPrivate(path string) error { return os.Mkdir(path, 0700) }
func checkPermissions(_ string, info os.FileInfo) error {
	if info.Mode().Perm()&0077 != 0 || int(info.Sys().(*syscall.Stat_t).Uid) != os.Geteuid() {
		return invalid
	}
	return nil
}
