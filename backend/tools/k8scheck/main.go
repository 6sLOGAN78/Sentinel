// Command k8scheck validates rendered Sentinel manifests before deployment.
package main

import (
	"flag"
	"fmt"
	"os"

	"github.com/6sLOGAN78/sentinel/tools/k8scheck/policy"
)

func main() {
	profile := flag.String("profile", "", "Sentinel manifest profile: base or kind")
	flag.Parse()
	if flag.NArg() != 0 {
		fmt.Fprintln(os.Stderr, "k8scheck: unexpected arguments")
		os.Exit(1)
	}
	if err := policy.Check(os.Stdin, *profile); err != nil {
		fmt.Fprintln(os.Stderr, "k8scheck:", err)
		os.Exit(1)
	}
}
