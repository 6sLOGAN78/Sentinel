package main

import (
	"bytes"
	"context"
	"errors"
	"testing"
	"time"

	"github.com/rs/zerolog"
	"github.com/stretchr/testify/require"

	"github.com/6sLOGAN78/sentinel/internal/config"
)

func setDatabaseEnv(t *testing.T) {
	t.Helper()

	t.Setenv("SENTINEL_PRIMARY.ENV", "test")
	t.Setenv("SENTINEL_DATABASE.HOST", "postgres")
	t.Setenv("SENTINEL_DATABASE.PORT", "5432")
	t.Setenv("SENTINEL_DATABASE.USER", "sentinel")
	t.Setenv("SENTINEL_DATABASE.PASSWORD", "synthetic-fixture")
	t.Setenv("SENTINEL_DATABASE.NAME", "sentinel")
	t.Setenv("SENTINEL_DATABASE.SSL_MODE", "disable")
	t.Setenv("SENTINEL_AUTH.JWT_SECRET", "")
}

func TestRunMigratesWithDeadline(t *testing.T) {
	setDatabaseEnv(t)

	var out bytes.Buffer

	called := false
	err := run(nil, &out, func(ctx context.Context, database config.DatabaseConfig, log zerolog.Logger) error {
		called = true
		deadline, ok := ctx.Deadline()
		require.True(t, ok)
		require.Positive(t, time.Until(deadline))
		require.LessOrEqual(t, time.Until(deadline), 2*time.Minute)
		require.Equal(t, "postgres", database.Host)
		require.Equal(t, "synthetic-fixture", database.Password)
		require.Equal(t, "disable", database.SSLMode)
		log.Info().Msg("migration fixture executed")

		return nil
	})
	require.NoError(t, err)
	require.True(t, called)
	require.Contains(t, out.String(), "migration fixture executed")
	require.NotContains(t, out.String(), "synthetic-fixture")
}

func TestRunRejectsInvalidInputsBeforeConnecting(t *testing.T) {
	for _, tc := range []struct {
		name string
		args []string
		key  string
		val  string
	}{
		{name: "flags", args: []string{"--password=synthetic-fixture"}},
		{name: "port", key: "SENTINEL_DATABASE.PORT", val: "invalid"},
		{name: "password required", key: "SENTINEL_DATABASE.PASSWORD"},
		{name: "plaintext production", key: "SENTINEL_PRIMARY.ENV", val: "production"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			setDatabaseEnv(t)
			if tc.key != "" {
				t.Setenv(tc.key, tc.val)
			}

			var out bytes.Buffer

			err := run(tc.args, &out, func(context.Context, config.DatabaseConfig, zerolog.Logger) error {
				t.Fatal("invalid input reached the database")

				return nil
			})
			require.Error(t, err)
			require.NotContains(t, err.Error(), "synthetic-fixture")
			require.Empty(t, out.String())
		})
	}
}

func TestRunScrubsMigrationErrors(t *testing.T) {
	setDatabaseEnv(t)

	for _, tc := range []struct {
		reason error
		want   string
	}{
		{errors.New("driver error with synthetic-fixture"), "PostgreSQL migration failed"},
		{context.DeadlineExceeded, "PostgreSQL migration deadline exceeded"},
	} {
		var out bytes.Buffer

		err := run(nil, &out, func(context.Context, config.DatabaseConfig, zerolog.Logger) error {
			return tc.reason
		})
		require.EqualError(t, err, tc.want)
		require.Empty(t, out.String())
	}
}
