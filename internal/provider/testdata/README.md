# Provider replay fixtures

These samples exercise CLI protocol parsing without contacting a model provider. Some captures have synthetic identifiers, and the fruit control uses a synthetic structured response with the original control marker.

Before committing a Claude stream, keep only the event type, subtype, model, permission mode and protocol tools in its initialization event. The provider tests check this boundary. For a tool inventory probe, use synthetic integration names and preserve the behavior the test exercises.
