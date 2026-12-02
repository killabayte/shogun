package provider

import (
	"bytes"
	"encoding/json"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// A control run can see user-specific configuration even when its task is synthetic.
// Keep just the init fields that describe the replayed protocol.
func TestPublishedClaudeInitFixtures(t *testing.T) {
	seen := 0
	err := filepath.WalkDir("testdata", func(path string, entry fs.DirEntry, err error) error {
		if err != nil || entry.IsDir() || !strings.HasSuffix(path, ".jsonl") {
			return err
		}
		file, err := os.Open(path)
		if err != nil {
			return err
		}
		defer file.Close()
		stream := json.NewDecoder(file)
		for {
			var raw json.RawMessage
			if err := stream.Decode(&raw); err != nil {
				if err == io.EOF {
					break
				}
				t.Fatalf("%s: invalid JSON: %v", path, err)
			}
			var kind struct{ Type, Subtype string }
			if err := json.Unmarshal(raw, &kind); err != nil {
				t.Fatalf("%s: invalid event: %v", path, err)
			}
			if kind.Type != "system" || kind.Subtype != "init" {
				continue
			}
			seen++
			var init struct {
				Type, Subtype, Model, PermissionMode string
				Tools                                []string
			}
			dec := json.NewDecoder(bytes.NewReader(raw))
			dec.DisallowUnknownFields()
			if err := dec.Decode(&init); err != nil {
				t.Errorf("%s: keep only protocol fields in published init events: %v", path, err)
			}
			for _, tool := range init.Tools {
				switch tool {
				case "Glob", "Grep", "Read", "StructuredOutput", "WebFetch":
				default:
					t.Errorf("%s: use a public fixture tool in the init event", path)
				}
			}
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	if seen == 0 {
		t.Fatal("expected to check at least one Claude init event")
	}
}
