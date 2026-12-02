module github.com/killabayte/shogun

go 1.26.3

require (
	github.com/pelletier/go-toml/v2 v2.4.3
	github.com/santhosh-tekuri/jsonschema/v6 v6.0.3
	gopkg.in/yaml.v3 v3.0.1
)

require golang.org/x/text v0.14.0 // indirect

// Superseded by v0.3.1, the first release with portable public test fixtures.
retract [v0.1.0, v0.3.0]
