package book

import (
	"encoding/json"
	"fmt"
	"regexp"
	"strings"
)

var sectionKey = regexp.MustCompile(`^[a-z0-9][a-z0-9-]{0,60}$`)

type Section struct {
	Key          string `json:"key"`
	Title        string `json:"title"`
	AfterChapter int    `json:"afterChapter"`
}

type SectionManifest struct {
	Sections []Section `json:"sections"`
}

func ParseSectionManifest(data []byte) (SectionManifest, error) {
	var manifest SectionManifest
	if err := json.Unmarshal(data, &manifest); err != nil {
		return manifest, err
	}
	seen := map[string]bool{}
	for _, section := range manifest.Sections {
		if !sectionKey.MatchString(section.Key) || section.Title == "" || section.AfterChapter < 0 || seen[section.Key] {
			return manifest, fmt.Errorf("invalid section %q", section.Key)
		}
		seen[section.Key] = true
	}
	return manifest, nil
}

func bookObjectFolder(prefix, bookID string) string {
	prefix = strings.Trim(prefix, "/")
	if prefix == "" {
		prefix = "books"
	}
	return prefix + "/" + bookID
}

func SectionManifestObjectKey(prefix, bookID string) string {
	return bookObjectFolder(prefix, bookID) + "/sections.json"
}

func SectionObjectKey(prefix, bookID, key string) (string, bool) {
	if bookID == "" || !sectionKey.MatchString(key) {
		return "", false
	}
	return bookObjectFolder(prefix, bookID) + "/section-" + key + ".pdf", true
}
