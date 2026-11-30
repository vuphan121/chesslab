package book

import "testing"

func TestSectionObjectKey(t *testing.T) {
	if key, ok := SectionObjectKey("books/", "calculation", "front-matter"); !ok || key != "books/calculation/section-front-matter.pdf" {
		t.Fatalf("got %q %v", key, ok)
	}
	for _, bad := range []string{"", "../x", "a/b", "A", "-a", "a.pdf"} {
		if _, ok := SectionObjectKey("books", "calculation", bad); ok {
			t.Fatalf("accepted %q", bad)
		}
	}
	if got := SectionManifestObjectKey("", "calculation"); got != "books/calculation/sections.json" {
		t.Fatalf("manifest key %q", got)
	}
}

func TestParseSectionManifest(t *testing.T) {
	manifest, err := ParseSectionManifest([]byte(`{"sections":[{"key":"front-matter","title":"Front matter","afterChapter":0,"firstPage":1}]}`))
	if err != nil || len(manifest.Sections) != 1 {
		t.Fatalf("%v %v", manifest, err)
	}
	for _, bad := range []string{
		`{"sections":[{"key":"../a","title":"A","afterChapter":0}]}`,
		`{"sections":[{"key":"a","title":"","afterChapter":0}]}`,
		`{"sections":[{"key":"a","title":"A","afterChapter":-1}]}`,
		`{"sections":[{"key":"a","title":"A"},{"key":"a","title":"B"}]}`,
		`not json`,
	} {
		if _, err := ParseSectionManifest([]byte(bad)); err == nil {
			t.Fatalf("accepted %s", bad)
		}
	}
}
