// Command pgmigrate applies Sentinel's embedded PostgreSQL migrations.
package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"math"
	"os"
	"time"

	"github.com/rs/zerolog"

	"github.com/6sLOGAN78/sentinel/internal/config"
	"github.com/6sLOGAN78/sentinel/internal/database"
)

const operationTimeout = 2 * time.Minute

func main() {
	if err := run(os.Args[1:], os.Stdout, database.Migrate); err != nil {
		fmt.Fprintln(os.Stderr, "pgmigrate:", err)
		os.Exit(1)
	}
}

func run(
	args []string,
	out io.Writer,
	migrate func(context.Context, config.DatabaseConfig, zerolog.Logger) error,
) error {
	if len(args) != 0 {
		return errors.New("usage: pgmigrate (configure through the environment)")
	}

	cfg, err := config.Load(config.ServicePGMigrate)
	if err != nil || cfg.Database.Port < 1 || cfg.Database.Port > math.MaxUint16 {
		return errors.New("invalid PostgreSQL migration configuration")
	}
	if cfg.Database.Password == "" {
		return errors.New("SENTINEL_DATABASE.PASSWORD is not set")
	}

	ctx, cancel := context.WithTimeout(context.Background(), operationTimeout)
	defer cancel()

	err = migrate(ctx, cfg.Database, zerolog.New(out))
	switch {
	case err == nil:
		return nil
	case errors.Is(err, context.DeadlineExceeded), ctx.Err() != nil:
		return errors.New("PostgreSQL migration deadline exceeded")
	default:
		// Driver errors can include connection details. Emit a fixed message.
		return errors.New("PostgreSQL migration failed")
	}
}
