using './main.bicep'

param name = 'stapp-CHANGEME-prod'
param location = 'centralus'
param sku = 'Free'
param tags = {
  project: 'CHANGEME-website'
  env: 'prod'
}
