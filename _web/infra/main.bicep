targetScope = 'resourceGroup'

@description('Name of the Static Web App resource')
param name string

@description('Azure region for the Static Web App. SWA is region-restricted, so this is not derived from the resource group location.')
@allowed([
  'centralus'
  'eastus2'
  'eastasia'
  'westeurope'
  'westus2'
])
param location string = 'centralus'

@description('SWA pricing tier')
@allowed([
  'Free'
  'Standard'
])
param sku string = 'Free'

@description('Resource tags')
param tags object = {}

resource swa 'Microsoft.Web/staticSites@2023-12-01' = {
  name: name
  location: location
  tags: tags
  sku: {
    name: sku
    tier: sku
  }
  properties: {
    // Deployed from Azure DevOps via the deployment token, not GitHub/ADO source integration.
    provider: 'None'
    // Let staticwebapp.config.json (shipped in the build) drive routing/headers.
    allowConfigFileUpdates: true
    stagingEnvironmentPolicy: 'Enabled'
    buildProperties: {
      skipGithubActionWorkflowGeneration: true
    }
  }
}

output name string = swa.name
output defaultHostname string = swa.properties.defaultHostname
